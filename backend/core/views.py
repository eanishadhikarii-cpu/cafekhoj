import hashlib
import logging
import re
from datetime import timedelta
from django.conf import settings
from django.contrib.auth import authenticate
from django.core.cache import cache
from django.db import transaction
from django.db.models import Count, Q
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import views, generics, status, permissions, serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.response import Response
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from .throttling import (
    CafeKhojScopedRateThrottle,
    clear_login_failures,
    get_client_ip,
    get_login_lockout_remaining,
    record_login_failure,
)
from .token_serializers import PasswordAwareTokenRefreshSerializer

from .models import (
    User, Location, AuditLog, AnalyticsEvent, EmailOTP, PasswordResetChallenge,
    DeviceSession, DeviceAuthorizationRequest, PlatformAdministrator, AdminNotification,
    SecurityEvent,
)
from business.security.turnstile import verify_turnstile_token
from .serializers import (
    UserSerializer, RegisterSerializer, LocationSerializer,
    AuditLogSerializer, AnalyticsEventSerializer, VerifyOTPSerializer,
    ResendOTPSerializer, DeviceSessionSerializer,
    DeviceAuthorizationRequestSerializer, PlatformAdministratorSerializer,
    AdminNotificationSerializer, PasswordResetRequestSerializer,
    PasswordResetConfirmSerializer
)
from .email import send_otp_verification_email, send_password_reset_email
from .cloudinary_service import (
    CLOUDINARY_FOLDER_MAP,
    CloudinaryConfigurationError,
    CloudinaryUploadError,
    ImageValidationError,
    delete_image_from_cloudinary,
    upload_image_to_cloudinary,
)

logger = logging.getLogger(__name__)


def get_device_identifier(request):
    """
    Extracts a stable client-provided or fingerprint-derived device identifier.
    Accepts body/query parameters as well as X-Device-Id headers so browser
    clients avoid unnecessary CORS preflight headers.
    """
    device_id = None
    data = getattr(request, 'data', None)
    if isinstance(data, dict):
        device_id = data.get('device_id')
    if not device_id and hasattr(request, 'query_params'):
        device_id = request.query_params.get('device_id')
    if not device_id:
        device_id = request.headers.get('X-Device-Id') or request.META.get('HTTP_X_DEVICE_ID')
    if not device_id:
        # Construct fallback fingerprint from IP + User Agent
        raw = f"{get_client_ip(request)}-{request.META.get('HTTP_USER_AGENT', 'unknown')}"
        device_id = hashlib.sha256(raw.encode('utf-8')).hexdigest()[:32]
    cleaned = re.sub(r'[^a-zA-Z0-9_.:-]', '', str(device_id).strip())[:128]
    return cleaned or hashlib.sha256(b'default-device').hexdigest()[:32]


def _set_auth_cookies(
    response: Response,
    access_token: str,
    refresh_token: str | None = None,
    access_max_age: int | None = None,
    refresh_max_age: int | None = None,
) -> Response:
    response['Cache-Control'] = 'no-store'
    response['Pragma'] = 'no-cache'
    if access_max_age is None:
        access_max_age = int(settings.SIMPLE_JWT['ACCESS_TOKEN_LIFETIME'].total_seconds())
    response.set_cookie(
        key=getattr(settings, 'JWT_ACCESS_COOKIE_NAME', 'cafekhoj_access'),
        value=access_token,
        max_age=access_max_age,
        httponly=True,
        secure=getattr(settings, 'JWT_COOKIE_SECURE', False),
        samesite=getattr(settings, 'JWT_COOKIE_SAMESITE', 'Lax'),
        path='/',
    )
    if refresh_token:
        if refresh_max_age is None:
            refresh_max_age = int(settings.SIMPLE_JWT['REFRESH_TOKEN_LIFETIME'].total_seconds())
        response.set_cookie(
            key=getattr(settings, 'JWT_REFRESH_COOKIE_NAME', 'cafekhoj_refresh'),
            value=refresh_token,
            max_age=refresh_max_age,
            httponly=True,
            secure=getattr(settings, 'JWT_COOKIE_SECURE', False),
            samesite=getattr(settings, 'JWT_COOKIE_SAMESITE', 'Lax'),
            path='/',
        )
    return response


def _verify_turnstile_for_request(request, expected_action: str, identifier: str = '') -> Response | None:
    data = getattr(request, 'data', None)
    token = None
    if isinstance(data, dict):
        token = (
            data.get('turnstile_token')
            or data.get('cf_turnstile_response')
            or data.get('cf-turnstile-response')
        )
    ip_addr = get_client_ip(request)
    result = verify_turnstile_token(token, ip_addr, expected_action=expected_action)
    if result.success:
        return None

    event_type = 'turnstile_replayed' if result.error_code == 'replayed_turnstile_token' else 'turnstile_failed'
    SecurityEvent.record(
        event_type=event_type,
        severity='warning',
        ip_address=ip_addr,
        identifier=identifier,
        endpoint=getattr(request, 'path', ''),
        action=expected_action,
        details={'error_code': result.error_code},
    )
    return Response(
        {'error': result.message, 'error_code': result.error_code},
        status=result.status_code,
    )


def _clear_auth_cookies(response: Response) -> Response:
    samesite = getattr(settings, 'JWT_COOKIE_SAMESITE', 'Lax')
    response.delete_cookie(
        key=getattr(settings, 'JWT_ACCESS_COOKIE_NAME', 'cafekhoj_access'),
        path='/',
        samesite=samesite,
    )
    response.delete_cookie(
        key=getattr(settings, 'JWT_REFRESH_COOKIE_NAME', 'cafekhoj_refresh'),
        path='/',
        samesite=samesite,
    )
    return response


def get_device_name(request):
    name = None
    data = getattr(request, 'data', None)
    if isinstance(data, dict):
        name = data.get('device_name')
    if not name:
        name = request.headers.get('X-Device-Name') or request.META.get('HTTP_X_DEVICE_NAME')
    if not name:
        ua = request.META.get('HTTP_USER_AGENT', 'Browser / Mobile Client')
        name = ua[:80]
    return str(name).strip()[:255]


# -------------------------------------------------------------
# Service Root and Health Handlers (resolves 404 on / and /api/v1)
# -------------------------------------------------------------

def root_view(request):
    """
    Root endpoint for https://cafekhoj-api.onrender.com/
    Provides service discovery and operational status (eliminates GET / 404).
    """
    from django.http import JsonResponse
    return JsonResponse({
        'service': 'cafekhoj-api',
        'status': 'healthy',
        'version': '1.0.0',
        'project': 'CafeKhoj (Jhapa, Nepal)',
        'api_root': '/api/v1/',
        'documentation': '/api/v1/health/'
    }, status=200)


def api_v1_root_view(request):
    """
    API v1 index endpoint for https://cafekhoj-api.onrender.com/api/v1/
    (eliminates GET /api/v1 404).
    """
    from django.http import JsonResponse
    return JsonResponse({
        'service': 'cafekhoj-api',
        'version': 'v1',
        'status': 'active',
        'endpoints': {
            'health': '/healthz/',
            'auth_register': '/api/v1/auth/register/',
            'auth_verify_otp': '/api/v1/auth/verify-otp/',
            'auth_resend_otp': '/api/v1/auth/resend-otp/',
            'auth_login': '/api/v1/auth/login/',
            'auth_me': '/api/v1/auth/me/',
            'cafes': '/api/v1/cafes/',
            'locations': '/api/v1/locations/',
            'categories': '/api/v1/categories/',
            'facilities': '/api/v1/facilities/',
            'search': '/api/v1/search/',
            'business_dashboard': '/api/v1/business/dashboard/',
            'admin_dashboard': '/api/v1/admin-api/dashboard/'
        }
    }, status=200)


def health_check(request):
    """
    Lightweight health-check endpoint for Render / load balancers.
    Requires no authentication and actively verifies database connectivity.
    """
    from django.http import JsonResponse
    from django.db import connection

    try:
        connection.ensure_connection()
        db_status = 'connected'
    except Exception:
        logger.exception('Database health check failed')
        from django.conf import settings
        return JsonResponse({
            'status': 'unhealthy',
            'database': 'unavailable' if not settings.DEBUG else 'connection_error',
            'service': 'cafekhoj-api'
        }, status=503)

    return JsonResponse({
        'status': 'healthy',
        'database': db_status,
        'service': 'cafekhoj-api'
    }, status=200)


# -------------------------------------------------------------
# Authentication & Verification Views
# -------------------------------------------------------------

class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = [CafeKhojScopedRateThrottle]
    throttle_scope = 'register'

    def create(self, request, *args, **kwargs):
        email_hint = str(request.data.get('email', '')).strip().lower() if isinstance(request.data, dict) else ''
        turnstile_err = _verify_turnstile_for_request(request, 'register', identifier=email_hint)
        if turnstile_err is not None:
            return turnstile_err
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        return Response({
            'user': UserSerializer(user).data,
            'requires_verification': True,
            'email': user.email,
            'message': 'Account registered successfully. A 6-digit verification code has been sent to your email.'
        }, status=status.HTTP_201_CREATED)


class VerifyOTPView(views.APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = [CafeKhojScopedRateThrottle]
    throttle_scope = 'otp_verify'

    def post(self, request):
        email_hint = str(request.data.get('email', '')).strip().lower() if isinstance(request.data, dict) else ''
        turnstile_err = _verify_turnstile_for_request(request, 'verify_otp', identifier=email_hint)
        if turnstile_err is not None:
            return turnstile_err
        serializer = VerifyOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data['email'].strip().lower()
        code = serializer.validated_data['code'].strip()

        user = User.objects.filter(email__iexact=email).first()
        if not user:
            SecurityEvent.record(
                event_type='otp_failed',
                severity='warning',
                ip_address=get_client_ip(request),
                identifier=email,
                endpoint=request.path,
                action='verify_otp',
                details={'reason': 'unknown_email'},
            )
            return Response(
                {'error': 'Invalid or expired verification code.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if user.is_email_verified:
            return Response({'message': 'Email is already verified. You may proceed to login.', 'verified': True})

        is_valid, msg = EmailOTP.verify_otp(email, code)
        if not is_valid:
            SecurityEvent.record(
                event_type='otp_failed',
                severity='warning',
                ip_address=get_client_ip(request),
                identifier=email,
                user=user,
                endpoint=request.path,
                action='verify_otp',
                details={'reason': 'invalid_or_expired'},
            )
            return Response({'error': msg}, status=status.HTTP_400_BAD_REQUEST)

        user.is_email_verified = True
        user.is_active = True
        user.save(update_fields=['is_email_verified', 'is_active'])

        AuditLog.objects.create(
            actor_user=user,
            action='email_verified',
            entity_type='User',
            entity_id=str(user.id),
            details={'email': user.email, 'method': 'otp'}
        )

        return Response({
            'message': 'Email verified successfully. You may now log in to CafeKhoj.',
            'verified': True
        }, status=status.HTTP_200_OK)


class ResendOTPView(views.APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = [CafeKhojScopedRateThrottle]
    throttle_scope = 'otp_resend'

    def post(self, request):
        email_hint = str(request.data.get('email', '')).strip().lower() if isinstance(request.data, dict) else ''
        turnstile_err = _verify_turnstile_for_request(request, 'resend_otp', identifier=email_hint)
        if turnstile_err is not None:
            return turnstile_err
        serializer = ResendOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data['email'].strip().lower()

        user = User.objects.filter(email__iexact=email).first()
        if not user:
            # Generic response avoids email enumeration.
            return Response({
                'message': 'If an unverified account uses that email, a new 6-digit verification code has been sent.'
            }, status=status.HTTP_200_OK)

        if user.is_email_verified:
            return Response({'message': 'Email is already verified. You may log in.', 'verified': True})

        # Cooldown check: 60 seconds
        recent_otp = EmailOTP.objects.filter(
            email__iexact=email,
            created_at__gte=timezone.now() - timedelta(seconds=60)
        ).first()

        if recent_otp:
            return Response({
                'error': 'Please wait 60 seconds between verification code requests.'
            }, status=status.HTTP_429_TOO_MANY_REQUESTS)

        hourly_count = EmailOTP.objects.filter(
            email__iexact=email,
            created_at__gte=timezone.now() - timedelta(hours=1),
        ).count()
        if hourly_count >= 5:
            return Response({
                'error': 'Too many verification code requests for this account. Please try again later.'
            }, status=status.HTTP_429_TOO_MANY_REQUESTS)

        # Generate new OTP & dispatch email
        plain_code = EmailOTP.generate_otp(email=user.email, user=user)
        send_otp_verification_email(
            recipient_email=user.email,
            otp_code=plain_code,
            recipient_name=user.first_name or user.username
        )

        return Response({
            'message': 'A new 6-digit verification code has been sent to your email.'
        }, status=status.HTTP_200_OK)


class PasswordResetRequestView(views.APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = [CafeKhojScopedRateThrottle]
    throttle_scope = 'password_reset_request'

    def post(self, request):
        email_hint = str(request.data.get('email', '')).strip().lower() if isinstance(request.data, dict) else ''
        turnstile_err = _verify_turnstile_for_request(request, 'forgot_password', identifier=email_hint)
        if turnstile_err is not None:
            return turnstile_err
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data['email'].strip().lower()
        ip_addr = get_client_ip(request)
        user = User.objects.filter(email__iexact=email, is_active=True).first()

        SecurityEvent.record(
            event_type='password_reset_requested',
            severity='info',
            ip_address=ip_addr,
            identifier=email,
            user=user,
            endpoint=request.path,
            action='forgot_password',
        )

        # Per-account limit: 3 reset requests per 15 minutes (generic 202 prevents enumeration).
        acct_rl_key = f"cafekhoj:pwd_reset_acct:{hashlib.sha256(email.encode('utf-8')).hexdigest()[:24]}"
        acct_count = cache.get(acct_rl_key) or 0
        if user and acct_count < 3:
            recent = PasswordResetChallenge.objects.filter(
                user=user, created_at__gte=timezone.now() - timedelta(seconds=60)
            ).exists()
            if not recent:
                cache.set(acct_rl_key, acct_count + 1, timeout=900)
                challenge, code = PasswordResetChallenge.issue(user)
                sent = send_password_reset_email(user.email, code, user.first_name or user.username)
                if not sent:
                    challenge.is_used = True
                    challenge.save(update_fields=['is_used'])
                    # Do not reveal whether the address belongs to an account.
                    logger.error('Password reset email delivery failed.')

        return Response({
            'message': 'If an active account uses that address, reset instructions will be sent. If no email arrives, contact support.'
        }, status=status.HTTP_202_ACCEPTED)


class PasswordResetConfirmView(views.APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = [CafeKhojScopedRateThrottle]
    throttle_scope = 'password_reset_confirm'

    def post(self, request):
        email_hint = str(request.data.get('email', '')).strip().lower() if isinstance(request.data, dict) else ''
        turnstile_err = _verify_turnstile_for_request(request, 'reset_password', identifier=email_hint)
        if turnstile_err is not None:
            return turnstile_err
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data['user']

        with transaction.atomic():
            challenge = PasswordResetChallenge.objects.select_for_update().filter(
                user=user, is_used=False
            ).order_by('-created_at').first()
            if not challenge or not challenge.check_code(serializer.validated_data['code']):
                return Response({'error': 'Invalid or expired reset code.'}, status=status.HTTP_400_BAD_REQUEST)

            user.set_password(serializer.validated_data['password'])
            user.password_changed_at = timezone.now()
            user.save(update_fields=['password', 'password_changed_at'])
            PasswordResetChallenge.objects.filter(user=user, is_used=False).update(is_used=True)
            DeviceSession.objects.filter(user=user, is_active=True).update(is_active=False)
            AuditLog.objects.create(
                actor_user=user,
                action='password_reset',
                entity_type='User',
                entity_id=str(user.id),
                details={'method': 'email_otp'},
            )

        return Response({'message': 'Password reset successfully. Please sign in with your new password.'})


class LoginView(views.APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = [CafeKhojScopedRateThrottle]
    throttle_scope = 'login'
    require_admin_role = False

    def post(self, request):
        if not isinstance(request.data, dict):
            return Response(
                {'error': 'Invalid request payload.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        raw_username = request.data.get('username')
        raw_password = request.data.get('password')
        username = raw_username.strip() if isinstance(raw_username, str) else ''
        password = raw_password if isinstance(raw_password, str) else ''

        if not username or not password:
            return Response(
                {'error': 'Username/email and password are required.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        turnstile_action = 'admin_login' if self.require_admin_role else 'login'
        turnstile_err = _verify_turnstile_for_request(request, turnstile_action, identifier=username)
        if turnstile_err is not None:
            return turnstile_err

        ip_addr = get_client_ip(request)
        lockout_remaining = get_login_lockout_remaining(username, ip_addr)
        if lockout_remaining > 0:
            SecurityEvent.record(
                event_type='login_locked',
                severity='high',
                ip_address=ip_addr,
                identifier=username,
                endpoint=request.path,
                action=turnstile_action,
                details={'retry_after': lockout_remaining},
            )
            res = Response(
                {
                    'error': f'Too many failed login attempts. Please try again in {lockout_remaining} seconds.',
                    'retry_after': lockout_remaining,
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )
            res['Retry-After'] = str(lockout_remaining)
            return res

        # Try authenticating with username or email
        user = authenticate(username=username, password=password)
        if not user:
            user_obj = User.objects.filter(email__iexact=username).first()
            if user_obj:
                user = authenticate(username=user_obj.username, password=password)

        if not user:
            target_user = User.objects.filter(Q(username__iexact=username) | Q(email__iexact=username)).first()
            is_admin_target = bool(target_user and target_user.is_platform_admin())
            lock_seconds = record_login_failure(username, ip_addr)
            SecurityEvent.record(
                event_type='admin_login_failed' if is_admin_target else 'login_failed',
                severity='high' if (is_admin_target or lock_seconds > 0) else 'warning',
                ip_address=ip_addr,
                identifier=username,
                user=target_user,
                endpoint=request.path,
                action=turnstile_action,
                details={'lock_seconds': lock_seconds},
            )
            if lock_seconds > 0:
                SecurityEvent.record(
                    event_type='login_locked',
                    severity='high',
                    ip_address=ip_addr,
                    identifier=username,
                    user=target_user,
                    endpoint=request.path,
                    action=turnstile_action,
                    details={'retry_after': lock_seconds},
                )
                if is_admin_target:
                    AdminNotification.notify(
                        title=f'Suspicious Admin Login Lockout: {username}',
                        message=f'Repeated failed login attempts detected for administrator account from IP {ip_addr}.',
                        severity='critical',
                        notification_type='security_alert',
                        link='/admin',
                    )
                res = Response(
                    {
                        'error': f'Too many failed login attempts. Please try again in {lock_seconds} seconds.',
                        'retry_after': lock_seconds,
                    },
                    status=status.HTTP_429_TOO_MANY_REQUESTS,
                )
                res['Retry-After'] = str(lock_seconds)
                return res
            return Response(
                {'error': 'Invalid credentials. Please check your username/email and password.'},
                status=status.HTTP_401_UNAUTHORIZED
            )

        if self.require_admin_role and not user.is_platform_admin():
            SecurityEvent.record(
                event_type='admin_login_failed',
                severity='high',
                ip_address=ip_addr,
                identifier=username,
                user=user,
                endpoint=request.path,
                action='admin_login',
                details={'reason': 'non_admin_role'},
            )
            return Response(
                {'error': 'Administrator privileges are required.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        if user.is_suspended:
            return Response(
                {'error': 'This account has been suspended by a platform administrator. Please contact support.'},
                status=status.HTTP_403_FORBIDDEN
            )

        if not user.is_active:
            return Response(
                {'error': 'This account has been deactivated.'},
                status=status.HTTP_403_FORBIDDEN
            )

        # Enforce email verification for non-platform admins
        if not user.is_email_verified and not user.is_platform_admin():
            return Response({
                'error': 'Your email address is not yet verified. Please verify your email with the 6-digit code sent upon registration.',
                'requires_verification': True,
                'email': user.email
            }, status=status.HTTP_403_FORBIDDEN)

        clear_login_failures(username, ip_addr)

        if user.is_platform_admin() and getattr(settings, 'ADMIN_MFA_REQUIRED', False):
            otp_code = str(request.data.get('otp_code') or '').strip()
            if not otp_code:
                plain_code = EmailOTP.generate_otp(email=user.email, user=user)
                send_otp_verification_email(
                    recipient_email=user.email,
                    otp_code=plain_code,
                    recipient_name=user.first_name or user.username,
                )
                SecurityEvent.record(
                    event_type='admin_mfa_required',
                    severity='info',
                    ip_address=ip_addr,
                    identifier=user.email,
                    user=user,
                    endpoint=request.path,
                    action='admin_mfa',
                )
                return Response(
                    {
                        'error': 'Administrator multi-factor verification code sent to your email.',
                        'requires_admin_mfa': True,
                        'email': user.email,
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )
            is_valid, msg = EmailOTP.verify_otp(user.email, otp_code)
            if not is_valid:
                SecurityEvent.record(
                    event_type='admin_login_failed',
                    severity='high',
                    ip_address=ip_addr,
                    identifier=user.email,
                    user=user,
                    endpoint=request.path,
                    action='admin_mfa',
                    details={'reason': 'invalid_mfa_otp'},
                )
                return Response({'error': msg}, status=status.HTTP_401_UNAUTHORIZED)

        # -------------------------------------------------------------
        # Operator Device Authorization Policy (1 active authorized device)
        # -------------------------------------------------------------
        device_id = get_device_identifier(request)
        device_name = get_device_name(request)
        user_agent = request.META.get('HTTP_USER_AGENT', '')

        if user.is_business_owner():
            active_sessions = DeviceSession.objects.filter(user=user, is_active=True)
            has_matching_session = active_sessions.filter(device_id=device_id).exists()

            if active_sessions.exists() and not has_matching_session:
                # Operator has an active device elsewhere: block login and submit request for platform admin review
                auth_req, created = DeviceAuthorizationRequest.objects.get_or_create(
                    user=user,
                    device_id=device_id,
                    status='pending',
                    defaults={
                        'device_name': device_name,
                        'ip_address': ip_addr,
                        'user_agent': user_agent
                    }
                )

                if created:
                    AdminNotification.objects.create(
                        notification_type='device_auth_pending',
                        link='/admin/devices',
                        title=f"Device Authorization Required: {user.email}",
                        message=f"Operator {user.email} attempted login from unauthorized device '{device_name}' (IP: {ip_addr}). Maximum 1 device permitted.",
                        severity='warning',
                    )
                    AuditLog.objects.create(
                        actor_user=user,
                        action='device_authorization_requested',
                        entity_type='DeviceAuthorizationRequest',
                        entity_id=str(auth_req.id),
                        details={'device_name': device_name, 'ip_address': ip_addr},
                        ip_address=ip_addr or None,
                    )

                return Response({
                    'status': 'device_authorization_required',
                    'error': 'New device detected. Operator accounts are restricted to 1 active authorized device. An authorization request has been submitted to platform administrators for review.',
                    'device_id': device_id,
                    'device_name': device_name,
                    'request_id': auth_req.id
                }, status=status.HTTP_403_FORBIDDEN)

            # Register or update active device session
            DeviceSession.objects.update_or_create(
                user=user,
                device_id=device_id,
                defaults={
                    'device_name': device_name,
                    'ip_address': ip_addr,
                    'user_agent': user_agent,
                    'is_active': True,
                    'last_active_at': timezone.now()
                }
            )

        # Issue JWT tokens + set HttpOnly cookies & CSRF token
        refresh = RefreshToken.for_user(user)
        if user.password_changed_at:
            refresh['password_version'] = int(user.password_changed_at.timestamp())

        access_max_age = None
        refresh_max_age = None
        if user.is_platform_admin():
            admin_access_lt = timedelta(minutes=int(getattr(settings, 'ADMIN_ACCESS_TOKEN_LIFETIME_MINUTES', 30)))
            admin_refresh_lt = timedelta(hours=int(getattr(settings, 'ADMIN_REFRESH_TOKEN_LIFETIME_HOURS', 12)))
            refresh.set_exp(lifetime=admin_refresh_lt)
            refresh.access_token.set_exp(lifetime=admin_access_lt)
            access_max_age = int(admin_access_lt.total_seconds())
            refresh_max_age = int(admin_refresh_lt.total_seconds())
            SecurityEvent.record(
                event_type='admin_login_success',
                severity='info',
                ip_address=ip_addr,
                identifier=user.email,
                user=user,
                endpoint=request.path,
                action='admin_login' if self.require_admin_role else 'login',
            )

        access_str = str(refresh.access_token)
        refresh_str = str(refresh)
        get_token(request)

        res = Response({
            'user': UserSerializer(user).data,
            'access': access_str,
            'refresh': refresh_str,
            'message': 'Login successful.'
        })
        return _set_auth_cookies(
            res,
            access_str,
            refresh_str,
            access_max_age=access_max_age,
            refresh_max_age=refresh_max_age,
        )


class AdminLoginView(LoginView):
    throttle_scope = 'admin_login'
    require_admin_role = True


class CookieTokenRefreshView(views.APIView):
    """
    Refreshes access tokens using either the HttpOnly refresh cookie (browser clients)
    or JSON body `refresh` (backward compatibility for API/mobile/test clients).
    Enforces token rotation and blacklisting to prevent refresh-token replay.
    """
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = [CafeKhojScopedRateThrottle]
    throttle_scope = 'token_refresh'

    def post(self, request):
        refresh_token = (
            (request.data.get('refresh') if isinstance(request.data, dict) else None)
            or request.COOKIES.get(getattr(settings, 'JWT_REFRESH_COOKIE_NAME', 'cafekhoj_refresh'))
        )
        if not refresh_token:
            return Response({'detail': 'Refresh token is required.'}, status=status.HTTP_401_UNAUTHORIZED)

        serializer = PasswordAwareTokenRefreshSerializer(data={'refresh': refresh_token})
        try:
            serializer.is_valid(raise_exception=True)
        except serializers.ValidationError as exc:
            detail_str = str(exc.detail).lower()
            if 'inactive' in detail_str or 'suspended' in detail_str:
                res = Response({'detail': 'Account is inactive or suspended.'}, status=status.HTTP_401_UNAUTHORIZED)
                return _clear_auth_cookies(res)
            raise
        except AuthenticationFailed as exc:
            res = Response({'detail': str(exc)}, status=status.HTTP_401_UNAUTHORIZED)
            return _clear_auth_cookies(res)
        except TokenError:
            res = Response({'detail': 'Refresh token is invalid or expired.'}, status=status.HTTP_401_UNAUTHORIZED)
            return _clear_auth_cookies(res)

        data = serializer.validated_data
        access_str = data.get('access')
        new_refresh_str = data.get('refresh')
        get_token(request)
        res = Response(data, status=status.HTTP_200_OK)
        if access_str:
            _set_auth_cookies(res, access_str, new_refresh_str)
        return res


class LogoutView(views.APIView):
    """Blacklists the refresh token and clears HttpOnly authentication cookies."""
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        refresh_token = (
            (request.data.get('refresh') if isinstance(request.data, dict) else None)
            or request.COOKIES.get(getattr(settings, 'JWT_REFRESH_COOKIE_NAME', 'cafekhoj_refresh'))
        )
        if refresh_token:
            try:
                token = RefreshToken(refresh_token)
                token.blacklist()
            except Exception:
                pass
        res = Response({'message': 'Logged out successfully.'}, status=status.HTTP_200_OK)
        return _clear_auth_cookies(res)


class MeView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        res = Response(UserSerializer(request.user).data)
        res['Cache-Control'] = 'no-store'
        return res

    def patch(self, request):
        old_public_id = request.user.avatar_public_id
        serializer = UserSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated_user = serializer.save()
        if old_public_id and updated_user.avatar_public_id != old_public_id:
            delete_image_from_cloudinary(old_public_id)
        return Response(serializer.data)


class ImageUploadView(views.APIView):
    """
    Secure authenticated endpoint to validate and upload images to Cloudinary.
    Never exposes Cloudinary API secrets to the client.
    """
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]
    throttle_classes = [CafeKhojScopedRateThrottle]
    throttle_scope = 'upload'

    def post(self, request):
        uploaded_file = request.FILES.get('image') or request.FILES.get('file')
        image_type = (request.data.get('image_type') or 'cafe_gallery').strip()
        raw_cafe_id = request.data.get('cafe_id')

        if image_type not in CLOUDINARY_FOLDER_MAP:
            return Response(
                {'error': f"Invalid image_type. Allowed: {', '.join(CLOUDINARY_FOLDER_MAP.keys())}."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        cafe_id = None
        if raw_cafe_id not in (None, '', 'null', 'undefined'):
            try:
                cafe_id = int(raw_cafe_id)
            except (TypeError, ValueError):
                return Response({'error': 'Invalid cafe_id.'}, status=status.HTTP_400_BAD_REQUEST)

        if image_type != 'profile':
            if cafe_id is not None:
                from cafes.models import Cafe
                from business.models import BusinessMembership
                cafe = get_object_or_404(Cafe, pk=cafe_id)
                if not request.user.is_platform_admin():
                    is_member = BusinessMembership.objects.filter(cafe=cafe, user=request.user).exists()
                    if not is_member:
                        return Response(
                            {'error': 'You are not authorized to upload images for this cafe.'},
                            status=status.HTTP_403_FORBIDDEN,
                        )
            elif not (request.user.is_business_owner() or request.user.is_platform_admin()):
                return Response(
                    {'error': 'Cafe Operator or Administrator permissions are required for this upload type.'},
                    status=status.HTTP_403_FORBIDDEN,
                )

        try:
            result = upload_image_to_cloudinary(uploaded_file, image_type=image_type, cafe_id=cafe_id)
        except ImageValidationError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except CloudinaryConfigurationError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except CloudinaryUploadError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        return Response(result, status=status.HTTP_201_CREATED)


# -------------------------------------------------------------
# Operator Device Management
# -------------------------------------------------------------

class OperatorDeviceListView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        devices = DeviceSession.objects.filter(user=request.user).order_by('-last_active_at')
        current_device_id = get_device_identifier(request)
        data = DeviceSessionSerializer(devices, many=True).data
        for d in data:
            d['is_current_device'] = (d['device_id'] == current_device_id)
        return Response(data)


class OperatorDeauthorizeDeviceView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        device = get_object_or_404(DeviceSession, pk=pk, user=request.user)
        device.is_active = False
        device.save(update_fields=['is_active'])
        AuditLog.objects.create(
            actor_user=request.user,
            action='device_revoked',
            entity_type='DeviceSession',
            entity_id=str(device.id),
            details={'device_name': device.device_name},
            ip_address=get_client_ip(request) or None,
        )
        return Response({'message': f"Device '{device.device_name}' deauthorized successfully."})


# -------------------------------------------------------------
# Platform Admin Device Authorization & Notifications
# -------------------------------------------------------------

class AdminDeviceRequestsListView(generics.ListAPIView):
    serializer_class = DeviceAuthorizationRequestSerializer
    permission_classes = [permissions.IsAdminUser]

    def get_queryset(self):
        qs = DeviceAuthorizationRequest.objects.all().select_related('user', 'reviewed_by')
        req_status = self.request.query_params.get('status')
        if req_status:
            qs = qs.filter(status=req_status)
        return qs.order_by('-created_at')


class AdminDeviceRequestReviewView(views.APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request, pk):
        auth_req = get_object_or_404(DeviceAuthorizationRequest, pk=pk)
        decision = request.data.get('decision') # 'approve' or 'reject'
        admin_notes = request.data.get('admin_notes', '')

        if decision not in ('approve', 'reject'):
            return Response({'error': 'Decision must be approve or reject.'}, status=status.HTTP_400_BAD_REQUEST)

        auth_req.status = 'approved' if decision == 'approve' else 'rejected'
        auth_req.reviewed_by = request.user
        auth_req.reviewed_at = timezone.now()
        auth_req.admin_notes = admin_notes
        auth_req.save()

        if decision == 'approve':
            # Deactivate prior sessions for this operator (strictly enforcing 1 active device)
            DeviceSession.objects.filter(user=auth_req.user).update(is_active=False)

            # Activate the new device session
            DeviceSession.objects.update_or_create(
                user=auth_req.user,
                device_id=auth_req.device_id,
                defaults={
                    'device_name': auth_req.device_name,
                    'ip_address': auth_req.ip_address,
                    'user_agent': auth_req.user_agent,
                    'is_active': True,
                    'last_active_at': timezone.now()
                }
            )

        AuditLog.objects.create(
            actor_user=request.user,
            action=f'device_{decision}d',
            entity_type='DeviceAuthorizationRequest',
            entity_id=str(auth_req.id),
            details={'target_user': auth_req.user.email, 'device_name': auth_req.device_name},
            ip_address=get_client_ip(request) or None,
        )

        return Response({
            'message': f"Device authorization request {decision}d successfully.",
            'request': DeviceAuthorizationRequestSerializer(auth_req).data
        })


class AdminNotificationListView(generics.ListAPIView):
    serializer_class = AdminNotificationSerializer
    permission_classes = [permissions.IsAdminUser]

    def get_queryset(self):
        qs = AdminNotification.objects.all()
        is_read = self.request.query_params.get('is_read')
        if is_read is not None:
            qs = qs.filter(is_read=is_read.lower() in ('true', '1'))
        return qs.order_by('-created_at')


class AdminNotificationMarkReadView(views.APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request, pk):
        notif = get_object_or_404(AdminNotification, pk=pk)
        notif.is_read = True
        notif.save(update_fields=['is_read'])
        return Response({'message': 'Notification marked as read.'})


class AdminNotificationMarkAllReadView(views.APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request):
        AdminNotification.objects.filter(is_read=False).update(is_read=True)
        return Response({'message': 'All notifications marked as read.'})


# -------------------------------------------------------------
# Platform Administrator Accounts & 2-Admin Limit
# -------------------------------------------------------------

class AdminPlatformUsersListView(generics.ListAPIView):
    serializer_class = PlatformAdministratorSerializer
    permission_classes = [permissions.IsAdminUser]

    def get_queryset(self):
        return PlatformAdministrator.objects.all().select_related('user', 'designated_by').order_by('created_at')


class AdminPlatformDelegateView(views.APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request):
        # Only primary platform admin can designate a second administrator
        is_primary = PlatformAdministrator.objects.filter(user=request.user, is_primary=True).exists()
        if not is_primary and not request.user.is_superuser:
            return Response({
                'error': 'Only the primary project owner platform administrator can designate additional administrators.'
            }, status=status.HTTP_403_FORBIDDEN)

        email = request.data.get('email', '').strip().lower()
        full_name = request.data.get('full_name', '').strip()
        notes = request.data.get('notes', '')

        if not email:
            return Response({'error': 'Email is required.'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            current_count = PlatformAdministrator.objects.select_for_update().count()
            if current_count >= 2:
                return Response({
                    'error': 'Maximum limit of 2 platform administrators has already been reached. Revoke an existing administrator before adding another.'
                }, status=status.HTTP_400_BAD_REQUEST)

            user = User.objects.filter(email__iexact=email).first()
            if not user:
                user = User.objects.create_user(
                    username=email.split('@')[0],
                    email=email,
                    first_name=full_name.split(' ')[0] if full_name else 'Platform',
                    last_name=' '.join(full_name.split(' ')[1:]) if len(full_name.split(' ')) > 1 else 'Admin',
                    role='admin',
                    is_staff=True,
                    is_superuser=True,
                    is_email_verified=True
                )
            else:
                user.role = 'admin'
                user.is_staff = True
                user.is_superuser = True
                user.is_email_verified = True
                user.save()

            admin_rec = PlatformAdministrator.objects.create(
                user=user,
                is_primary=False,
                designated_by=request.user,
                notes=notes
            )

            AuditLog.objects.create(
                actor_user=request.user,
                action='administrator_delegated',
                entity_type='PlatformAdministrator',
                entity_id=str(admin_rec.id),
                details={'delegated_user': user.email, 'assigned_by': request.user.email}
            )

        return Response({
            'message': f"User {user.email} successfully designated as the 2nd platform administrator.",
            'administrator': PlatformAdministratorSerializer(admin_rec).data
        }, status=status.HTTP_201_CREATED)


# -------------------------------------------------------------
# Locations, Analytics, and Audit Logs
# -------------------------------------------------------------

class LocationListView(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = LocationSerializer
    pagination_class = None

    def get_queryset(self):
        return Location.objects.filter(is_active=True).annotate(
            cafe_count=Count('cafes', filter=Q(cafes__publication_status='published'))
        ).order_by('city', 'neighbourhood')


class AnalyticsTrackView(views.APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [CafeKhojScopedRateThrottle]
    throttle_scope = 'analytics'

    def post(self, request):
        if not isinstance(request.data, dict):
            return Response({'error': 'Invalid payload.'}, status=status.HTTP_400_BAD_REQUEST)
        serializer = AnalyticsEventSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({'status': 'tracked'}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class AuditLogListView(generics.ListAPIView):
    permission_classes = [permissions.IsAdminUser]
    serializer_class = AuditLogSerializer
    queryset = AuditLog.objects.all().order_by('-created_at')


class AdminSecurityEventsView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        if not request.user.is_platform_admin():
            return Response({'error': 'Platform administrator access required.'}, status=status.HTTP_403_FORBIDDEN)

        since_24h = timezone.now() - timedelta(hours=24)
        recent_qs = SecurityEvent.objects.select_related('user').order_by('-created_at')
        events = [
            {
                'id': ev.id,
                'event_type': ev.event_type,
                'severity': ev.severity,
                'ip_address': ev.ip_address,
                'identifier': ev.identifier,
                'username': ev.user.username if ev.user else None,
                'endpoint': ev.endpoint,
                'action': ev.action,
                'details': ev.details,
                'created_at': ev.created_at,
            }
            for ev in recent_qs[:50]
        ]

        summary_24h = {
            'failed_logins': SecurityEvent.objects.filter(
                event_type__in=('login_failed', 'admin_login_failed'),
                created_at__gte=since_24h,
            ).count(),
            'lockouts': SecurityEvent.objects.filter(
                event_type='login_locked',
                created_at__gte=since_24h,
            ).count(),
            'turnstile_failures': SecurityEvent.objects.filter(
                event_type__in=('turnstile_failed', 'turnstile_replayed'),
                created_at__gte=since_24h,
            ).count(),
            'admin_logins': SecurityEvent.objects.filter(
                event_type='admin_login_success',
                created_at__gte=since_24h,
            ).count(),
        }
        return Response({'summary_24h': summary_24h, 'events': events})
