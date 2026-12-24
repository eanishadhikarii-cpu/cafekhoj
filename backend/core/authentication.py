from django.conf import settings
from django.middleware.csrf import CsrfViewMiddleware
from rest_framework import exceptions
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication


class _CSRFCheck(CsrfViewMiddleware):
    def _reject(self, request, reason):
        return reason


class PasswordVersionJWTAuthentication(JWTAuthentication):
    """Reject stale tokens and tokens belonging to inactive/suspended accounts."""

    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        if getattr(user, 'is_suspended', False):
            raise AuthenticationFailed('This account has been suspended by a platform administrator.')
        changed_at = user.password_changed_at
        token_password_version = validated_token.get('password_version')
        if changed_at and token_password_version != int(changed_at.timestamp()):
            raise AuthenticationFailed('This session ended after a password reset. Please sign in again.')
        return user


class CookieJWTAuthentication(PasswordVersionJWTAuthentication):
    """
    Supports both standard Authorization: Bearer <token> headers (for API/mobile/tests)
    and HttpOnly access-token cookies (for browser clients) with CSRF enforcement on
    unsafe cookie-authenticated requests.
    """

    def enforce_csrf(self, request):
        check = _CSRFCheck(lambda req: None)
        check.process_request(request)
        reason = check.process_view(request, None, (), {})
        if reason:
            raise exceptions.PermissionDenied(f'CSRF Failed: {reason}')

    def authenticate(self, request):
        header = self.get_header(request)
        if header is not None:
            return super().authenticate(request)

        cookie_name = getattr(settings, 'JWT_ACCESS_COOKIE_NAME', 'cafekhoj_access')
        raw_token = request.COOKIES.get(cookie_name)
        if not raw_token:
            return None

        validated_token = self.get_validated_token(raw_token)
        user = self.get_user(validated_token)
        if request.method not in ('GET', 'HEAD', 'OPTIONS', 'TRACE'):
            self.enforce_csrf(request)
        return (user, validated_token)
