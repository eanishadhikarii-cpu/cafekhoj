import csv
import io
from datetime import datetime, timedelta
from rest_framework import generics, views, status, permissions, serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from django.utils import timezone
from django.db import transaction
from django.db.models import Count, Avg, Sum, Q
from django.shortcuts import get_object_or_404

from .models import (
    BusinessClaim, BusinessMembership, Notification, PlanFeature, Promotion,
    Subscription, SubscriptionHistory, SubscriptionPayment, SubscriptionPlan,
    SubscriptionRequest,
)
from .serializers import (
    BusinessClaimSerializer, BusinessMembershipSerializer, NotificationSerializer,
    PromotionSerializer, SubscriptionHistorySerializer, SubscriptionPaymentSerializer,
    SubscriptionPlanSerializer, SubscriptionRequestSerializer, SubscriptionSerializer,
)
from .entitlements import (
    PRIVILEGE_KEYS,
    assign_and_activate_subscription,
    create_notification,
    get_cafe_entitlements,
    get_plan_default_privileges,
    notify_cafe_owners,
    record_subscription_history,
)
from .security.turnstile import verify_turnstile_token
from core.throttling import CafeKhojScopedRateThrottle, get_client_ip
from cafes.models import Cafe, Category, Facility, OpeningHour, MenuItem, MenuCategory
from reviews.models import Review, ReviewReport
from core.models import User, Location, AuditLog, AnalyticsEvent, AdminNotification


class BusinessClaimCreateListView(generics.ListCreateAPIView):
    serializer_class = BusinessClaimSerializer
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [CafeKhojScopedRateThrottle]
    throttle_scope = 'public_inquiry'

    def get_queryset(self):
        user = self.request.user
        if user.is_platform_admin():
            status_param = self.request.query_params.get('status')
            if status_param:
                return BusinessClaim.objects.filter(status=status_param).select_related('cafe', 'claimant')
            return BusinessClaim.objects.all().select_related('cafe', 'claimant')
        return BusinessClaim.objects.filter(claimant=user).select_related('cafe', 'claimant')

    def perform_create(self, serializer):
        token = self.request.data.get('turnstile_token') if isinstance(self.request.data, dict) else None
        t_res = verify_turnstile_token(token, get_client_ip(self.request), expected_action='claim_cafe')
        if not t_res.success:
            raise serializers.ValidationError({'turnstile_token': t_res.message})
        user = self.request.user
        cafe = serializer.validated_data['cafe']
        with transaction.atomic():
            locked_cafe = Cafe.objects.select_for_update().get(pk=cafe.pk)
            if BusinessClaim.objects.filter(cafe=locked_cafe, claimant=user, status='pending').exists():
                raise serializers.ValidationError("You already have a pending claim for this cafe.")
            if BusinessMembership.objects.filter(cafe=locked_cafe, user=user).exists():
                raise serializers.ValidationError("You already manage this business.")
            claim = serializer.save(claimant=user)
        AdminNotification.notify(
            title=f'New Ownership Claim: {cafe.name}',
            message=f'{user.username} submitted an ownership claim for {cafe.name} ({cafe.cafe_code}).',
            severity='warning',
            notification_type='business_claim_pending',
            link='/admin',
        )
        AuditLog.objects.create(
            actor_user=user,
            action='submit_business_claim',
            entity_type='BusinessClaim',
            entity_id=str(claim.id),
            details={'cafe_id': cafe.id, 'cafe_code': cafe.cafe_code},
        )


class BusinessDashboardView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        # Cafes managed by user
        memberships = BusinessMembership.objects.filter(user=user).select_related('cafe', 'cafe__location')
        cafe_ids = [m.cafe_id for m in memberships]

        if not cafe_ids and not user.is_platform_admin():
            return Response({
                'managed_cafes': [],
                'total_views': 0,
                'total_direction_clicks': 0,
                'total_contact_clicks': 0,
                'average_rating': 0.0,
                'total_reviews': 0,
                'recent_reviews': [],
                'promotions': [],
                'active_subscriptions': []
            })

        if user.is_platform_admin() and not cafe_ids:
            # Platform admins can preview dashboard with all verified cafes
            cafe_ids = list(Cafe.objects.filter(verification_status='verified').values_list('id', flat=True)[:5])

        cafes = Cafe.objects.filter(id__in=cafe_ids)
        
        # Analytics calculations
        events = AnalyticsEvent.objects.filter(cafe_id__in=cafe_ids)
        views_count = events.filter(event_type='listing_view').count()
        dir_clicks = events.filter(event_type='direction_click').count()
        contact_clicks = events.filter(event_type='contact_click').count()

        # Reviews
        reviews = Review.objects.filter(cafe_id__in=cafe_ids).select_related('user', 'cafe').order_by('-created_at')[:8]
        from reviews.serializers import ReviewSerializer
        reviews_data = ReviewSerializer(reviews, many=True).data

        # Promos
        promos = Promotion.objects.filter(cafe_id__in=cafe_ids).order_by('-created_at')
        promos_data = PromotionSerializer(promos, many=True).data

        # Subscriptions
        subs = Subscription.objects.filter(cafe_id__in=cafe_ids).select_related('plan').order_by('-created_at')
        subs_data = SubscriptionSerializer(subs, many=True).data

        from cafes.serializers import CafeListSerializer
        return Response({
            'managed_cafes': CafeListSerializer(cafes, many=True).data,
            'total_views': views_count,
            'total_direction_clicks': dir_clicks,
            'total_contact_clicks': contact_clicks,
            'average_rating': round(cafes.aggregate(avg=Avg('average_rating'))['avg'] or 0.0, 2),
            'total_reviews': reviews.count(),
            'recent_reviews': reviews_data,
            'promotions': promos_data,
            'active_subscriptions': subs_data
        })


class PromotionListCreateView(generics.ListCreateAPIView):
    serializer_class = PromotionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        cafe_id = self.request.query_params.get('cafe_id')
        if self.request.user.is_platform_admin():
            qs = Promotion.objects.all().order_by('-created_at')
            return qs.filter(cafe_id=cafe_id) if cafe_id else qs

        if cafe_id:
            is_member = BusinessMembership.objects.filter(cafe_id=cafe_id, user=self.request.user).exists()
            if is_member:
                return Promotion.objects.filter(cafe_id=cafe_id).order_by('-created_at')
            # Never expose draft/pending/rejected promotions of unmanaged cafes
            return Promotion.objects.filter(cafe_id=cafe_id, status='active').order_by('-created_at')

        user_cafe_ids = BusinessMembership.objects.filter(user=self.request.user).values_list('cafe_id', flat=True)
        return Promotion.objects.filter(cafe_id__in=user_cafe_ids).order_by('-created_at')

    def perform_create(self, serializer):
        cafe = serializer.validated_data['cafe']
        if not self.request.user.is_platform_admin():
            if not BusinessMembership.objects.filter(cafe=cafe, user=self.request.user).exists():
                raise PermissionDenied("You do not manage this cafe.")
            privs = get_cafe_entitlements(cafe.id)['privileges']
            if not privs.get('promotional_banner'):
                raise PermissionDenied("Promotional campaigns require an active promotional banner privilege.")
            if serializer.validated_data.get('is_sponsored') and not privs.get('homepage_promotion'):
                raise PermissionDenied("Homepage sponsored promotions require the homepage promotion privilege.")
        serializer.save()


class PromotionDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = PromotionSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = Promotion.objects.all()

    def get_object(self):
        obj = super().get_object()
        if self.request.user.is_platform_admin():
            return obj
        is_member = BusinessMembership.objects.filter(cafe=obj.cafe, user=self.request.user).exists()
        if self.request.method in permissions.SAFE_METHODS and obj.status == 'active':
            return obj
        if not is_member:
            raise PermissionDenied("You do not have permission to access or modify this promotion.")
        return obj

    def perform_update(self, serializer):
        promo = self.get_object()
        if not self.request.user.is_platform_admin():
            target_cafe = serializer.validated_data.get('cafe')
            if target_cafe is not None and target_cafe.id != promo.cafe_id:
                raise PermissionDenied("Cafe ownership cannot be changed on a promotion.")
            privs = get_cafe_entitlements(promo.cafe_id)['privileges']
            if not privs.get('promotional_banner'):
                raise PermissionDenied("Promotional campaigns require an active promotional banner privilege.")
            if serializer.validated_data.get('is_sponsored', promo.is_sponsored) and not privs.get('homepage_promotion'):
                raise PermissionDenied("Homepage sponsored promotions require the homepage promotion privilege.")
        serializer.save()

    def perform_destroy(self, instance):
        if not self.request.user.is_platform_admin():
            if not BusinessMembership.objects.filter(cafe=instance.cafe, user=self.request.user).exists():
                raise PermissionDenied("You do not manage this cafe.")
        instance.delete()


class SubscriptionPlanListView(generics.ListAPIView):
    serializer_class = SubscriptionPlanSerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = None
    queryset = SubscriptionPlan.objects.filter(is_active=True).order_by('display_order', 'price')


class SubscriptionInquiryView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [CafeKhojScopedRateThrottle]
    throttle_scope = 'public_inquiry'

    def post(self, request):
        token = request.data.get('turnstile_token') if isinstance(request.data, dict) else None
        t_res = verify_turnstile_token(token, get_client_ip(request), expected_action='subscription_inquiry')
        if not t_res.success:
            return Response({'error': t_res.message, 'error_code': t_res.error_code}, status=t_res.status_code)
        cafe_id = request.data.get('cafe_id')
        plan_id = request.data.get('plan_id')
        payment_method_intent = request.data.get('payment_method_intent', 'Fonepay / Bank Transfer')
        notes = request.data.get('notes', '')

        cafe = get_object_or_404(Cafe, id=cafe_id)
        plan = get_object_or_404(SubscriptionPlan, id=plan_id)

        # Ensure user is owner/manager of this cafe or admin (staff cannot initiate billing changes)
        if not request.user.is_platform_admin():
            if not BusinessMembership.objects.filter(
                cafe=cafe, user=request.user, role__in=('owner', 'manager')
            ).exists():
                return Response({'error': 'Only cafe owners or managers can manage subscriptions.'}, status=status.HTTP_403_FORBIDDEN)

        now = timezone.now()
        is_free_plan = (plan.price <= 0 or plan.code == 'free')

        if is_free_plan:
            with transaction.atomic():
                # Deactivate prior active subscriptions when switching to Free Explorer
                Subscription.objects.filter(cafe=cafe, is_active=True).update(
                    is_active=False,
                    status='cancelled'
                )
                sub = Subscription.objects.create(
                    cafe=cafe,
                    plan=plan,
                    status='active',
                    started_at=now,
                    ends_at=None,
                    payment_reference=f"FREE-{cafe.id}-{int(now.timestamp())}",
                    is_active=True
                )

            AuditLog.objects.create(
                actor_user=request.user,
                action='subscription_free_activated',
                entity_type='Subscription',
                entity_id=str(sub.id),
                details={'cafe_name': cafe.name, 'plan_name': plan.name, 'price': 0.0}
            )

            return Response({
                'subscription': SubscriptionSerializer(sub).data,
                'message': f"Free Explorer plan is now active for '{cafe.name}'.",
                'status': 'active'
            }, status=status.HTTP_201_CREATED)

        # Paid plans: create pending_payment record until direct settlement is verified
        ends = now + timedelta(days=30 if plan.billing_period == 'monthly' else 365)

        sub = Subscription.objects.create(
            cafe=cafe,
            plan=plan,
            status='pending_payment',
            started_at=now,
            ends_at=ends,
            payment_reference=f"INQ-{cafe.id}-{plan.code}-{int(now.timestamp())}",
            is_active=False
        )

        AuditLog.objects.create(
            actor_user=request.user,
            action='subscription_inquiry',
            entity_type='Subscription',
            entity_id=str(sub.id),
            details={
                'cafe_name': cafe.name,
                'plan_name': plan.name,
                'price': float(plan.price),
                'method': payment_method_intent,
                'notes': notes
            }
        )

        return Response({
            'subscription': SubscriptionSerializer(sub).data,
            'message': (
                f"Activation request for '{plan.name}' (NPR {plan.price}) has been recorded with status Pending Payment Verification. "
                "Online payment gateway checkout is not configured; our accounts team will verify your settlement "
                "(Fonepay / eSewa / Khalti / Bank Transfer) before activating paid features."
            ),
            'status': 'pending_payment'
        }, status=status.HTTP_201_CREATED)


class CafeSubscriptionStatusView(views.APIView):
    """
    Returns current active subscription and recent subscription history for a managed cafe.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        cafe_id = request.query_params.get('cafe_id')
        if not cafe_id:
            return Response({'error': 'cafe_id query parameter is required.'}, status=status.HTTP_400_BAD_REQUEST)

        cafe = get_object_or_404(Cafe, id=cafe_id)
        if not request.user.is_platform_admin():
            if not BusinessMembership.objects.filter(cafe=cafe, user=request.user).exists():
                return Response({'error': 'You do not have management permissions for this cafe.'}, status=status.HTTP_403_FORBIDDEN)

        subs = Subscription.objects.filter(cafe=cafe).select_related('plan').order_by('-created_at')
        active_sub = subs.filter(is_active=True, status='active').first()
        pending_sub = subs.filter(status='pending_payment').first()
        requests_qs = SubscriptionRequest.objects.filter(cafe=cafe).select_related('plan', 'requested_by').order_by('-created_at')
        pending_req = requests_qs.filter(status='PENDING').first()
        history_qs = SubscriptionHistory.objects.filter(cafe=cafe).select_related('actor').order_by('-created_at')[:20]
        payments_qs = SubscriptionPayment.objects.filter(cafe=cafe).order_by('-created_at')[:10]
        entitlements = get_cafe_entitlements(cafe.id)

        return Response({
            'cafe_id': cafe.id,
            'cafe_code': cafe.cafe_code,
            'cafe_name': cafe.name,
            'entitlements': entitlements,
            'active_subscription': SubscriptionSerializer(active_sub).data if active_sub else None,
            'pending_subscription': SubscriptionSerializer(pending_sub).data if pending_sub else None,
            'pending_request': SubscriptionRequestSerializer(pending_req).data if pending_req else None,
            'requests': SubscriptionRequestSerializer(requests_qs[:15], many=True).data,
            'payments': SubscriptionPaymentSerializer(payments_qs, many=True).data,
            'subscription_history': SubscriptionHistorySerializer(history_qs, many=True).data,
            'history': SubscriptionSerializer(subs[:10], many=True).data,
        })


class CafeEntitlementsView(views.APIView):
    """Returns centralized backend entitlements for a cafe."""
    permission_classes = [permissions.AllowAny]

    def get(self, request, cafe_id):
        get_object_or_404(Cafe, pk=cafe_id)
        return Response(get_cafe_entitlements(cafe_id))


class BusinessAdvancedAnalyticsView(views.APIView):
    """Strictly entitlement-gated advanced analytics endpoint."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        cafe_id = request.query_params.get('cafe_id')
        if not cafe_id:
            return Response({'error': 'cafe_id query parameter is required.'}, status=status.HTTP_400_BAD_REQUEST)
        cafe = get_object_or_404(Cafe, pk=cafe_id)
        if not request.user.is_platform_admin():
            if not BusinessMembership.objects.filter(cafe=cafe, user=request.user).exists():
                return Response({'error': 'You do not manage this cafe.'}, status=status.HTTP_403_FORBIDDEN)
            ent = get_cafe_entitlements(cafe.id)
            if not ent['privileges'].get('advanced_analytics'):
                return Response(
                    {'error': 'Advanced analytics requires an active Premium Business or Business Plus subscription.'},
                    status=status.HTTP_403_FORBIDDEN,
                )

        events = AnalyticsEvent.objects.filter(cafe=cafe)
        return Response({
            'cafe_id': cafe.id,
            'cafe_code': cafe.cafe_code,
            'listing_views': events.filter(event_type='listing_view').count(),
            'direction_clicks': events.filter(event_type='direction_click').count(),
            'contact_clicks': events.filter(event_type='contact_click').count(),
            'website_clicks': events.filter(event_type='website_click').count(),
            'favourite_adds': events.filter(event_type='favourite_add').count(),
        })


class OwnerSubscriptionRequestCreateView(views.APIView):
    """
    Allows cafe owners to submit new, upgrade, downgrade, or renewal subscription requests.
    Submitting a request NEVER activates paid privileges directly.
    Prevents duplicate PENDING requests for the same cafe.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        cafe_id = request.data.get('cafe_id')
        plan_id = request.data.get('plan_id')
        request_type = (request.data.get('request_type') or 'new').strip().lower()
        payment_method = (request.data.get('payment_method') or request.data.get('payment_method_intent') or 'Fonepay Direct QR').strip()
        payment_reference = (request.data.get('payment_reference') or '').strip()
        reason = (request.data.get('reason') or request.data.get('notes') or '').strip()

        if request_type not in ('new', 'upgrade', 'downgrade', 'renewal'):
            return Response({'error': 'Invalid request_type.'}, status=status.HTTP_400_BAD_REQUEST)

        cafe = get_object_or_404(Cafe, pk=cafe_id)
        plan = get_object_or_404(SubscriptionPlan, pk=plan_id)

        if not plan.is_active:
            return Response({'error': 'This subscription plan is not currently available.'}, status=status.HTTP_400_BAD_REQUEST)

        if not request.user.is_platform_admin():
            if not BusinessMembership.objects.filter(
                cafe=cafe, user=request.user, role__in=('owner', 'manager')
            ).exists():
                return Response({'error': 'Only cafe owners or managers can submit subscription requests.'}, status=status.HTTP_403_FORBIDDEN)

        if payment_reference and SubscriptionPayment.objects.filter(
            payment_reference__iexact=payment_reference,
            verification_status='VERIFIED',
        ).exists():
            return Response(
                {'error': 'This payment reference has already been verified for another transaction.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if SubscriptionRequest.objects.filter(cafe=cafe, status='PENDING').exists():
            return Response(
                {'error': f"A pending subscription request already exists for {cafe.cafe_code or cafe.name}."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        now = timezone.now()
        active_sub = Subscription.objects.filter(cafe=cafe, is_active=True, status='active').first()
        # Owners request the configured plan duration; only an administrator
        # may change the period during review or manual assignment.
        duration_days = int(plan.duration_days or 30)
        req_ref = f"REQ-{cafe.cafe_code or cafe.id}-{int(now.timestamp())}"

        with transaction.atomic():
            # The cafe row serializes concurrent request submissions. The
            # conditional unique constraint is the final database safeguard.
            Cafe.objects.select_for_update().get(pk=cafe.pk)
            if SubscriptionRequest.objects.filter(cafe=cafe, status='PENDING').exists():
                return Response(
                    {'error': f"A pending subscription request already exists for {cafe.cafe_code or cafe.name}."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            sub_req = SubscriptionRequest.objects.create(
                request_reference=req_ref,
                cafe=cafe,
                requested_by=request.user,
                plan=plan,
                target_subscription=active_sub,
                request_type=request_type,
                amount_npr=plan.price,
                duration_days=duration_days,
                payment_method=payment_method,
                payment_reference=payment_reference,
                reason=reason,
                status='PENDING',
            )

            SubscriptionPayment.objects.create(
                cafe=cafe,
                request=sub_req,
                amount_npr=plan.price,
                currency=plan.currency or 'NPR',
                payment_method=payment_method,
                payment_reference=payment_reference or req_ref,
                verification_status='PENDING',
                notes=reason,
            )

            record_subscription_history(
                cafe=cafe,
                subscription=active_sub,
                actor=request.user,
                action='request_submitted',
                from_plan_code=active_sub.plan.code if active_sub else '',
                to_plan_code=plan.code,
                details={'request_reference': req_ref, 'request_type': request_type, 'amount_npr': float(plan.price)},
            )

        notify_cafe_owners(
            cafe,
            notification_type='request_received',
            title=f"Subscription Request Received ({req_ref})",
            message=(
                f"Your {request_type} request for {plan.name} (NPR {plan.price}) on "
                f"{cafe.cafe_code or cafe.name} has been received and is awaiting administrator verification."
            ),
            action_url='/business/dashboard',
            send_email=False,
        )

        admin_notif_type = 'renewal_request' if request_type == 'renewal' else 'subscription_request'
        create_notification(
            is_admin_notification=True,
            cafe=cafe,
            notification_type=admin_notif_type,
            title=f"New {request_type.title()} Request: {cafe.cafe_code or cafe.name} -> {plan.name}",
            message=(
                f"{request.user.username} requested {plan.name} (NPR {plan.price}). "
                f"Ref: {req_ref}. Payment verification required."
            ),
            action_url='/admin',
        )

        return Response(SubscriptionRequestSerializer(sub_req).data, status=status.HTTP_201_CREATED)


class OwnerCancellationRequestView(views.APIView):
    """
    Records a future-effective cancellation request.
    Existing paid privileges remain active until expiry, when Free Explorer is restored.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        cafe_id = request.data.get('cafe_id')
        reason = (request.data.get('reason') or '').strip()

        cafe = get_object_or_404(Cafe, pk=cafe_id)
        if not request.user.is_platform_admin():
            if not BusinessMembership.objects.filter(
                cafe=cafe, user=request.user, role__in=('owner', 'manager')
            ).exists():
                return Response({'error': 'Only cafe owners or managers can cancel subscriptions.'}, status=status.HTTP_403_FORBIDDEN)

        active_sub = Subscription.objects.filter(cafe=cafe, is_active=True, status='active').select_related('plan').first()
        if not active_sub or active_sub.plan.code == 'free':
            return Response({'error': 'No active paid subscription to cancel.'}, status=status.HTTP_400_BAD_REQUEST)

        if active_sub.cancel_at_period_end:
            return Response({'error': 'Cancellation is already scheduled for the end of this billing period.'}, status=status.HTTP_400_BAD_REQUEST)

        now = timezone.now()
        req_ref = f"CXL-{cafe.cafe_code or cafe.id}-{int(now.timestamp())}"

        with transaction.atomic():
            Cafe.objects.select_for_update().get(pk=cafe.pk)
            if SubscriptionRequest.objects.filter(
                cafe=cafe, request_type='cancellation', status='PENDING'
            ).exists():
                return Response({'error': 'A cancellation request is already pending review.'}, status=status.HTTP_400_BAD_REQUEST)
            active_sub = Subscription.objects.select_for_update().get(pk=active_sub.pk)
            if active_sub.cancel_at_period_end:
                return Response({'error': 'Cancellation is already scheduled for the end of this billing period.'}, status=status.HTTP_400_BAD_REQUEST)
            active_sub.cancel_at_period_end = True
            active_sub.cancellation_reason = reason
            active_sub.cancelled_at = now
            active_sub.save(update_fields=['cancel_at_period_end', 'cancellation_reason', 'cancelled_at', 'updated_at'])

            sub_req = SubscriptionRequest.objects.create(
                request_reference=req_ref,
                cafe=cafe,
                requested_by=request.user,
                plan=active_sub.plan,
                target_subscription=active_sub,
                request_type='cancellation',
                amount_npr=0,
                duration_days=0,
                reason=reason,
                status='PENDING',
            )

            record_subscription_history(
                cafe=cafe,
                subscription=active_sub,
                actor=request.user,
                action='cancellation_requested',
                from_plan_code=active_sub.plan.code,
                to_plan_code='free',
                details={'reason': reason, 'ends_at': active_sub.ends_at.isoformat() if active_sub.ends_at else None},
            )

        notify_cafe_owners(
            cafe,
            notification_type='cancellation_recorded',
            title=f"Cancellation Scheduled ({cafe.cafe_code or cafe.name})",
            message=(
                f"Your cancellation request for {active_sub.plan.name} has been recorded. "
                f"Your privileges remain active until expiry, after which Free Explorer will be restored."
            ),
            subscription=active_sub,
            action_url='/business/dashboard',
            send_email=True,
        )

        create_notification(
            is_admin_notification=True,
            cafe=cafe,
            subscription=active_sub,
            notification_type='cancellation_request',
            title=f"Cancellation Request: {cafe.cafe_code or cafe.name}",
            message=f"{request.user.username} requested cancellation of {active_sub.plan.name}. Reason: {reason or 'Not specified'}.",
            action_url='/admin',
        )

        return Response({
            'message': 'Cancellation recorded. Your paid privileges remain active until the end of the current period.',
            'subscription': SubscriptionSerializer(active_sub).data,
            'request': SubscriptionRequestSerializer(sub_req).data,
        }, status=status.HTTP_200_OK)


class NotificationListView(views.APIView):
    """Unified notification center for Cafe Owners (own notifications) and Admins."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        scope = request.query_params.get('scope', 'owner')
        if scope == 'admin' and request.user.is_platform_admin():
            qs = Notification.objects.filter(is_admin_notification=True)
        else:
            qs = Notification.objects.filter(recipient=request.user)

        unread_count = qs.filter(is_read=False).count()
        items = qs.select_related('cafe').order_by('-created_at')[:50]
        return Response({
            'unread_count': unread_count,
            'results': NotificationSerializer(items, many=True).data,
        })


class NotificationMarkReadView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        notif = get_object_or_404(Notification, pk=pk)
        if notif.is_admin_notification:
            if not request.user.is_platform_admin():
                return Response({'error': 'Forbidden'}, status=status.HTTP_403_FORBIDDEN)
        elif notif.recipient_id != request.user.id:
            return Response({'error': 'Forbidden'}, status=status.HTTP_403_FORBIDDEN)

        notif.is_read = True
        notif.read_at = timezone.now()
        notif.save(update_fields=['is_read', 'read_at'])
        return Response({'message': 'Notification marked as read.'})


class NotificationMarkAllReadView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        scope = request.data.get('scope', 'owner')
        now = timezone.now()
        if scope == 'admin' and request.user.is_platform_admin():
            Notification.objects.filter(is_admin_notification=True, is_read=False).update(is_read=True, read_at=now)
        else:
            Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True, read_at=now)
        return Response({'message': 'All notifications marked as read.'})


# -------------------------------------------------------------
# Admin Subscription Management APIs
# -------------------------------------------------------------

class AdminSubscriptionOverviewView(views.APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        now = timezone.now()
        soon_cutoff = now + timedelta(days=7)

        active_subs = Subscription.objects.filter(is_active=True, status='active').select_related('plan', 'cafe')
        total_cafes = Cafe.objects.count()
        featured_count = active_subs.filter(plan__code='featured').count()
        premium_count = active_subs.filter(plan__code='premium').count()
        bplus_count = active_subs.filter(plan__code='business_plus').count()
        paid_active = featured_count + premium_count + bplus_count
        free_count = max(0, total_cafes - paid_active)

        expiring_soon = active_subs.filter(ends_at__isnull=False, ends_at__gt=now, ends_at__lte=soon_cutoff).count()
        expired_count = Subscription.objects.filter(status='expired').count()
        pending_requests = SubscriptionRequest.objects.filter(status='PENDING').count()
        pending_renewals = SubscriptionRequest.objects.filter(status='PENDING', request_type='renewal').count()
        pending_cancellations = SubscriptionRequest.objects.filter(status='PENDING', request_type='cancellation').count()
        revenue = SubscriptionPayment.objects.filter(verification_status='VERIFIED').aggregate(total=Sum('amount_npr'))['total'] or 0

        # Searchable cafe subscription records
        q = (request.query_params.get('q') or '').strip()
        plan_filter = (request.query_params.get('plan') or '').strip()
        status_filter = (request.query_params.get('status') or '').strip()

        cafes_qs = Cafe.objects.all().select_related('location').order_by('id')
        if q:
            cafes_qs = cafes_qs.filter(
                Q(cafe_code__icontains=q) | Q(name__icontains=q) | Q(address__icontains=q)
            )

        records = []
        for cafe in cafes_qs:
            ent = get_cafe_entitlements(cafe.id)
            if plan_filter and ent['plan_code'] != plan_filter:
                continue
            if status_filter and ent['status'] != status_filter:
                continue
            records.append({
                'cafe_id': cafe.id,
                'cafe_code': cafe.cafe_code,
                'cafe_name': cafe.name,
                'city': cafe.location.city if cafe.location else '',
                **ent,
            })

        try:
            page = max(1, int(request.query_params.get('page', '1')))
        except (TypeError, ValueError):
            page = 1
        page_size = 25
        record_count = len(records)
        pages = max(1, (record_count + page_size - 1) // page_size)
        records = records[(page - 1) * page_size:page * page_size]

        return Response({
            'metrics': {
                'total_cafes': total_cafes,
                'free_explorer_cafes': free_count,
                'featured_showcase_cafes': featured_count,
                'premium_business_cafes': premium_count,
                'business_plus_cafes': bplus_count,
                'active_subscriptions': active_subs.count(),
                'pending_requests': pending_requests,
                'expiring_soon': expiring_soon,
                'expired_subscriptions': expired_count,
                'pending_renewals': pending_renewals,
                'pending_cancellations': pending_cancellations,
                'recorded_revenue_npr': float(revenue),
            },
            'records': records,
            'record_count': record_count,
            'page': page,
            'pages': pages,
        })


class AdminPlanListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAdminUser]
    serializer_class = SubscriptionPlanSerializer
    pagination_class = None
    queryset = SubscriptionPlan.objects.all().order_by('display_order', 'price')


class AdminPlanDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [permissions.IsAdminUser]
    serializer_class = SubscriptionPlanSerializer
    queryset = SubscriptionPlan.objects.all()


def _parse_duration_days(raw_value, default_days: int = 30) -> int:
    """Validate subscription duration_days in [1, 3650] without silently ignoring 0 or negatives."""
    if raw_value is None or raw_value == '':
        days = int(default_days)
    elif isinstance(raw_value, bool):
        raise ValueError('duration_days must be an integer between 1 and 3650.')
    else:
        days = int(raw_value)
    if days < 1 or days > 3650:
        raise ValueError('duration_days must be an integer between 1 and 3650.')
    return days


class AdminAssignSubscriptionView(views.APIView):
    """
    Core Admin-Controlled Plan Assignment endpoint.
    Allows admins to assign/activate any plan for any registered cafe (with or without an owner request),
    customize individual privileges, verify payment, and set activation date + duration.
    """
    permission_classes = [permissions.IsAdminUser]

    def post(self, request):
        cafe_id = request.data.get('cafe_id')
        cafe_code = (request.data.get('cafe_code') or '').strip()
        plan_id = request.data.get('plan_id')

        if cafe_id:
            cafe = get_object_or_404(Cafe, pk=cafe_id)
        elif cafe_code:
            cafe = get_object_or_404(Cafe, cafe_code__iexact=cafe_code)
        else:
            return Response({'error': 'cafe_id or cafe_code is required.'}, status=status.HTTP_400_BAD_REQUEST)

        plan = get_object_or_404(SubscriptionPlan, pk=plan_id)

        raw_start = request.data.get('started_at')
        started_at = None
        if raw_start:
            try:
                started_at = datetime.fromisoformat(str(raw_start).replace('Z', '+00:00'))
                if timezone.is_naive(started_at):
                    started_at = timezone.make_aware(started_at)
            except ValueError:
                return Response({'error': 'Invalid started_at ISO timestamp.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            duration_days = _parse_duration_days(
                request.data.get('duration_days'),
                default_days=int(plan.duration_days or 30),
            )
        except (TypeError, ValueError) as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        privilege_overrides = request.data.get('privilege_overrides') or {}
        payment_reference = (request.data.get('payment_reference') or '').strip()
        payment_method = (request.data.get('payment_method') or 'Admin Verified Settlement').strip()
        notes = (request.data.get('notes') or '').strip()

        sub = assign_and_activate_subscription(
            cafe=cafe,
            plan=plan,
            admin_user=request.user,
            started_at=started_at,
            duration_days=duration_days,
            privilege_overrides=privilege_overrides,
            payment_reference=payment_reference,
            payment_method=payment_method,
            notes=notes,
            action='assigned',
        )

        return Response({
            'subscription': SubscriptionSerializer(sub).data,
            'entitlements': get_cafe_entitlements(cafe.id),
        }, status=status.HTTP_201_CREATED)


class AdminSubscriptionActionView(views.APIView):
    """
    Admin lifecycle controls on an existing Subscription:
    upgrade, downgrade, customize_privileges, extend, renew, suspend, reactivate, cancel, revoke_privileges.
    """
    permission_classes = [permissions.IsAdminUser]

    def post(self, request, pk):
        sub = get_object_or_404(Subscription.objects.select_related('cafe', 'plan'), pk=pk)
        action = (request.data.get('action') or '').strip().lower()
        now = timezone.now()

        if action in ('upgrade', 'downgrade'):
            new_plan = get_object_or_404(SubscriptionPlan, pk=request.data.get('plan_id'))
            try:
                duration_days = _parse_duration_days(
                    request.data.get('duration_days'),
                    default_days=int(new_plan.duration_days or 30),
                )
            except (TypeError, ValueError) as exc:
                return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
            new_sub = assign_and_activate_subscription(
                cafe=sub.cafe,
                plan=new_plan,
                admin_user=request.user,
                duration_days=duration_days,
                privilege_overrides=request.data.get('privilege_overrides'),
                payment_reference=request.data.get('payment_reference', ''),
                notes=request.data.get('notes', ''),
                action=action,
            )
            return Response(SubscriptionSerializer(new_sub).data)

        if action == 'customize_privileges':
            overrides = request.data.get('privilege_overrides') or {}
            if not isinstance(overrides, dict):
                return Response({'error': 'privilege_overrides must be an object.'}, status=status.HTTP_400_BAD_REQUEST)
            clean_overrides = {k: v for k, v in overrides.items() if k in PRIVILEGE_KEYS}
            sub.privilege_overrides = clean_overrides
            sub.save(update_fields=['privilege_overrides', 'updated_at'])
            record_subscription_history(
                cafe=sub.cafe, subscription=sub, actor=request.user,
                action='privileges_updated', from_plan_code=sub.plan.code, to_plan_code=sub.plan.code,
                details={'overrides': clean_overrides},
            )
            notify_cafe_owners(
                sub.cafe, notification_type='privileges_updated',
                title=f"Privileges Updated ({sub.cafe.cafe_code or sub.cafe.name})",
                message=f"An administrator updated feature privileges for your {sub.plan.name} plan.",
                subscription=sub,
            )
            return Response(SubscriptionSerializer(sub).data)

        if action in ('extend', 'renew'):
            try:
                days = _parse_duration_days(
                    request.data.get('duration_days'),
                    default_days=int(sub.duration_days or sub.plan.duration_days or 30),
                )
            except (TypeError, ValueError) as exc:
                return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
            base_dt = sub.ends_at if (sub.ends_at and sub.ends_at > now) else now
            sub.ends_at = base_dt + timedelta(days=days)
            sub.status = 'active'
            sub.is_active = True
            sub.cancel_at_period_end = False
            sub.save(update_fields=['ends_at', 'status', 'is_active', 'cancel_at_period_end', 'updated_at'])
            record_subscription_history(
                cafe=sub.cafe, subscription=sub, actor=request.user,
                action=action, from_plan_code=sub.plan.code, to_plan_code=sub.plan.code,
                details={'added_days': days, 'new_ends_at': sub.ends_at.isoformat()},
            )
            notify_cafe_owners(
                sub.cafe, notification_type='subscription_renewed',
                title=f"Subscription Renewed: {sub.plan.name}",
                message=f"Your {sub.plan.name} subscription for {sub.cafe.cafe_code or sub.cafe.name} has been extended by {days} days.",
                subscription=sub, send_email=True,
            )
            return Response(SubscriptionSerializer(sub).data)

        if action == 'suspend':
            reason = (request.data.get('reason') or 'Suspended by administrator').strip()
            sub.status = 'suspended'
            sub.is_active = False
            sub.suspended_at = now
            sub.suspension_reason = reason
            sub.save(update_fields=['status', 'is_active', 'suspended_at', 'suspension_reason', 'updated_at'])
            record_subscription_history(
                cafe=sub.cafe, subscription=sub, actor=request.user,
                action='suspended', from_plan_code=sub.plan.code, to_plan_code='free',
                details={'reason': reason},
            )
            notify_cafe_owners(
                sub.cafe, notification_type='privileges_updated',
                title=f"Subscription Suspended ({sub.cafe.cafe_code or sub.cafe.name})",
                message=f"Your {sub.plan.name} subscription was suspended. Reason: {reason}",
                subscription=sub, send_email=True,
            )
            return Response(SubscriptionSerializer(sub).data)

        if action == 'reactivate':
            if sub.ends_at and sub.ends_at <= now:
                try:
                    days = _parse_duration_days(
                        request.data.get('duration_days'),
                        default_days=int(sub.duration_days or 30),
                    )
                except (TypeError, ValueError) as exc:
                    return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
                sub.ends_at = now + timedelta(days=days)
            sub.status = 'active'
            sub.is_active = True
            sub.suspended_at = None
            sub.suspension_reason = ''
            sub.save(update_fields=['status', 'is_active', 'ends_at', 'suspended_at', 'suspension_reason', 'updated_at'])
            record_subscription_history(
                cafe=sub.cafe, subscription=sub, actor=request.user,
                action='reactivated', from_plan_code='free', to_plan_code=sub.plan.code,
                details={'ends_at': sub.ends_at.isoformat() if sub.ends_at else None},
            )
            return Response(SubscriptionSerializer(sub).data)

        if action in ('cancel', 'revoke_privileges'):
            reason = (request.data.get('reason') or 'Revoked by administrator').strip()
            sub.status = 'cancelled'
            sub.is_active = False
            sub.cancelled_at = now
            sub.cancellation_reason = reason
            sub.save(update_fields=['status', 'is_active', 'cancelled_at', 'cancellation_reason', 'updated_at'])
            record_subscription_history(
                cafe=sub.cafe, subscription=sub, actor=request.user,
                action=action, from_plan_code=sub.plan.code, to_plan_code='free',
                details={'reason': reason},
            )
            notify_cafe_owners(
                sub.cafe, notification_type='privileges_updated',
                title=f"Subscription Cancelled ({sub.cafe.cafe_code or sub.cafe.name})",
                message=f"Your {sub.plan.name} privileges have been revoked ({reason}). Free Explorer remains active.",
                subscription=sub, send_email=True,
            )
            return Response(SubscriptionSerializer(sub).data)

        return Response({'error': f"Unsupported action '{action}'."}, status=status.HTTP_400_BAD_REQUEST)


class AdminSubscriptionRequestListView(generics.ListAPIView):
    permission_classes = [permissions.IsAdminUser]
    serializer_class = SubscriptionRequestSerializer

    def get_queryset(self):
        qs = SubscriptionRequest.objects.all().select_related('cafe', 'plan', 'requested_by', 'reviewed_by')
        req_status = self.request.query_params.get('status')
        if req_status:
            qs = qs.filter(status=req_status.upper())
        req_type = self.request.query_params.get('request_type')
        if req_type:
            qs = qs.filter(request_type=req_type.lower())
        q = (self.request.query_params.get('q') or '').strip()
        if q:
            qs = qs.filter(
                Q(request_reference__icontains=q) | Q(cafe__cafe_code__icontains=q) | Q(cafe__name__icontains=q)
            )
        return qs.order_by('-created_at')


class AdminSubscriptionRequestReviewView(views.APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request, pk):
        with transaction.atomic():
            sub_req = get_object_or_404(
                SubscriptionRequest.objects.select_for_update(of=('self',)).select_related('cafe', 'plan', 'requested_by', 'target_subscription'),
                pk=pk,
            )
            if sub_req.status != 'PENDING':
                return Response(
                    {'error': f"Request {sub_req.request_reference} has already been processed ({sub_req.status})."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            decision = (request.data.get('decision') or '').strip().lower()
            if decision not in ('approve', 'reject'):
                return Response({'error': 'Decision must be approve or reject.'}, status=status.HTTP_400_BAD_REQUEST)

            admin_notes = (request.data.get('admin_notes') or '').strip()
            rejection_reason = (request.data.get('rejection_reason') or '').strip()
            now = timezone.now()

            sub_req.reviewed_by = request.user
            sub_req.reviewed_at = now
            sub_req.admin_notes = admin_notes

            if decision == 'reject':
                sub_req.status = 'REJECTED'
                sub_req.rejection_reason = rejection_reason
                sub_req.save()
                if sub_req.request_type == 'cancellation' and sub_req.target_subscription_id:
                    target = sub_req.target_subscription
                    target.cancel_at_period_end = False
                    target.cancelled_at = None
                    target.cancellation_reason = ''
                    target.save(update_fields=['cancel_at_period_end', 'cancelled_at', 'cancellation_reason', 'updated_at'])
                SubscriptionPayment.objects.filter(request=sub_req, verification_status='PENDING').update(
                    verification_status='FAILED', verified_by=request.user, verified_at=now
                )
                record_subscription_history(
                    cafe=sub_req.cafe, subscription=sub_req.target_subscription, actor=request.user,
                    action='request_rejected', to_plan_code=sub_req.plan.code,
                    details={'request_reference': sub_req.request_reference, 'reason': rejection_reason},
                )
                notify_cafe_owners(
                    sub_req.cafe, notification_type='subscription_rejected',
                    title=f"Subscription Request Rejected ({sub_req.request_reference})",
                    message=f"Your request for {sub_req.plan.name} was rejected. Reason: {rejection_reason or 'Contact support.'}",
                    send_email=True,
                )
                return Response(SubscriptionRequestSerializer(sub_req).data)

            # APPROVE
            if sub_req.request_type == 'cancellation':
                sub_req.status = 'APPROVED'
                sub_req.save()
                record_subscription_history(
                    cafe=sub_req.cafe, subscription=sub_req.target_subscription, actor=request.user,
                    action='request_approved', from_plan_code=sub_req.plan.code, to_plan_code='free',
                    details={'request_reference': sub_req.request_reference, 'type': 'cancellation'},
                )
                return Response(SubscriptionRequestSerializer(sub_req).data)

            assign_plan = sub_req.plan
            if request.data.get('assign_plan_id'):
                assign_plan = get_object_or_404(SubscriptionPlan, pk=request.data.get('assign_plan_id'))

            try:
                days = _parse_duration_days(
                    request.data.get('duration_days'),
                    default_days=int(sub_req.duration_days or assign_plan.duration_days or 30),
                )
            except (TypeError, ValueError) as exc:
                return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

            sub_req.status = 'APPROVED'
            sub_req.save()
            overrides = request.data.get('privilege_overrides') or {}
            if not isinstance(overrides, dict):
                return Response({'error': 'privilege_overrides must be an object.'}, status=status.HTTP_400_BAD_REQUEST)
            clean_overrides = {k: v for k, v in overrides.items() if k in PRIVILEGE_KEYS}
            pay_ref = (request.data.get('payment_reference') or sub_req.payment_reference or sub_req.request_reference).strip()

            if sub_req.request_type == 'renewal' and sub_req.target_subscription and sub_req.target_subscription.plan_id == assign_plan.id:
                target = sub_req.target_subscription
                base_dt = target.ends_at if (target.ends_at and target.ends_at > now) else now
                Subscription.objects.select_for_update().filter(
                    cafe=sub_req.cafe, is_active=True
                ).exclude(pk=target.pk).update(is_active=False, status='expired')
                target.ends_at = base_dt + timedelta(days=days)
                target.status = 'active'
                target.is_active = True
                target.cancel_at_period_end = False
                if clean_overrides:
                    target.privilege_overrides = clean_overrides
                target.save()
                result_sub = target
                record_subscription_history(
                    cafe=sub_req.cafe, subscription=target, actor=request.user,
                    action='renewed', from_plan_code=assign_plan.code, to_plan_code=assign_plan.code,
                    details={'request_reference': sub_req.request_reference, 'new_ends_at': target.ends_at.isoformat()},
                )
                notify_cafe_owners(
                    sub_req.cafe, notification_type='subscription_renewed',
                    title=f"Subscription Renewed: {assign_plan.name}",
                    message=f"Your renewal for {assign_plan.name} on {sub_req.cafe.cafe_code or sub_req.cafe.name} is approved.",
                    subscription=target, send_email=True,
                )
            else:
                result_sub = assign_and_activate_subscription(
                    cafe=sub_req.cafe,
                    plan=assign_plan,
                    admin_user=request.user,
                    duration_days=days,
                    privilege_overrides=overrides,
                    payment_reference=pay_ref,
                    payment_method=sub_req.payment_method or 'Admin Verified Settlement',
                    amount_npr=sub_req.amount_npr,
                    notes=admin_notes,
                    action='request_approved',
                )

            SubscriptionPayment.objects.filter(request=sub_req, verification_status='PENDING').update(
                verification_status='VERIFIED', subscription=result_sub, verified_by=request.user, verified_at=now
            )

            return Response({
                'request': SubscriptionRequestSerializer(sub_req).data,
                'subscription': SubscriptionSerializer(result_sub).data,
            })


class AdminSubscriptionHistoryListView(generics.ListAPIView):
    permission_classes = [permissions.IsAdminUser]
    serializer_class = SubscriptionHistorySerializer

    def get_queryset(self):
        qs = SubscriptionHistory.objects.all().select_related('cafe', 'actor')
        q = (self.request.query_params.get('q') or '').strip()
        if q:
            qs = qs.filter(Q(cafe__cafe_code__icontains=q) | Q(cafe__name__icontains=q) | Q(action__icontains=q))
        return qs.order_by('-created_at')


class AdminSubscriptionVerifyView(views.APIView):
    """
    Admin-only endpoint to verify paid subscription settlement and handle upgrades/downgrades.
    """
    permission_classes = [permissions.IsAdminUser]

    def post(self, request, pk):
        sub = get_object_or_404(Subscription, pk=pk)
        decision = request.data.get('decision')
        if decision not in ('approve', 'reject'):
            return Response({'error': 'Decision must be approve or reject.'}, status=status.HTTP_400_BAD_REQUEST)

        now = timezone.now()
        with transaction.atomic():
            if decision == 'approve':
                Subscription.objects.filter(cafe=sub.cafe, is_active=True).exclude(pk=sub.pk).update(
                    is_active=False,
                    status='expired'
                )
                sub.status = 'active'
                sub.is_active = True
                sub.started_at = now
                sub.ends_at = now + timedelta(days=30 if sub.plan.billing_period == 'monthly' else 365)
                sub.save()
            else:
                sub.status = 'cancelled'
                sub.is_active = False
                sub.save()

            AuditLog.objects.create(
                actor_user=request.user,
                action=f'subscription_{decision}d',
                entity_type='Subscription',
                entity_id=str(sub.id),
                details={'cafe_name': sub.cafe.name, 'plan_code': sub.plan.code}
            )

        return Response(SubscriptionSerializer(sub).data)


class AdminDashboardView(views.APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        now = timezone.now()
        thirty_days_ago = now - timedelta(days=30)

        total_cafes = Cafe.objects.count()
        published_cafes = Cafe.objects.filter(publication_status='published').count()
        verified_cafes = Cafe.objects.filter(verification_status='verified').count()
        pending_claims = BusinessClaim.objects.filter(status='pending').count()
        total_users = User.objects.count()
        published_reviews = Review.objects.filter(moderation_status='published').count()
        pending_reviews = Review.objects.filter(moderation_status='pending').count()
        reported_reviews = ReviewReport.objects.filter(status='pending').count()
        active_promotions = Promotion.objects.filter(status='active', end_at__gte=now).count()
        total_events = AnalyticsEvent.objects.count()

        return Response({
            'total_cafes': total_cafes,
            'published_cafes': published_cafes,
            'verified_cafes': verified_cafes,
            'pending_claims': pending_claims,
            'total_users': total_users,
            'published_reviews': published_reviews,
            'pending_reviews': pending_reviews,
            'reported_reviews': reported_reviews,
            'active_promotions': active_promotions,
            'total_events': total_events,
        })


class AdminClaimReviewView(views.APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request, pk):
        claim = get_object_or_404(BusinessClaim, pk=pk)
        decision = request.data.get('decision') # 'approve' or 'reject'
        admin_notes = request.data.get('admin_notes', '')
        rejection_reason = request.data.get('rejection_reason', '')

        if decision not in ('approve', 'reject'):
            return Response({'error': 'Decision must be either "approve" or "reject".'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            claim = get_object_or_404(BusinessClaim.objects.select_for_update(), pk=pk)
            locked_cafe = Cafe.objects.select_for_update().get(pk=claim.cafe_id)
            claim.reviewed_by = request.user
            claim.reviewed_at = timezone.now()
            claim.admin_notes = admin_notes

            if decision == 'approve':
                claim.status = 'approved'
                claim.save()

                # Add membership
                BusinessMembership.objects.get_or_create(
                    cafe=claim.cafe,
                    user=claim.claimant,
                    defaults={'role': 'owner'}
                )

                # Ownership claim approval sets CLAIMED (keep VERIFIED separate from claim approval)
                prev_status = claim.cafe.listing_status
                if claim.cafe.listing_status == 'UNVERIFIED':
                    claim.cafe.listing_status = 'CLAIMED'
                    claim.cafe.save(update_fields=['listing_status', 'updated_at'])
                    from cafes.models import BusinessStatusHistory
                    BusinessStatusHistory.objects.create(
                        cafe=claim.cafe,
                        previous_status=prev_status,
                        new_status='CLAIMED',
                        changed_by=request.user,
                        reason=admin_notes or f'Ownership claim #{claim.id} approved',
                    )

                # Upgrade claimant role to business/operator
                if claim.claimant.role == 'customer':
                    claim.claimant.role = 'business'
                    claim.claimant.save(update_fields=['role'])

                create_notification(
                    recipient=claim.claimant,
                    cafe=claim.cafe,
                    notification_type='claim_approved',
                    title=f'Ownership Claim Approved: {claim.cafe.name}',
                    message='Your ownership claim has been approved. You can now manage your business profile.',
                    action_url='/business/dashboard',
                )

                AuditLog.objects.create(
                    actor_user=request.user,
                    action='approve_business_claim',
                    entity_type='BusinessClaim',
                    entity_id=str(claim.id),
                    details={'cafe_name': claim.cafe.name, 'claimant': claim.claimant.username, 'listing_status': claim.cafe.listing_status}
                )
            else:
                claim.status = 'rejected'
                claim.rejection_reason = rejection_reason
                claim.save()

                # If no approved claims remain and listing was CLAIMED, revert to UNVERIFIED
                if claim.cafe.listing_status == 'CLAIMED' and not BusinessClaim.objects.filter(
                    cafe=claim.cafe, status='approved'
                ).exists():
                    claim.cafe.listing_status = 'UNVERIFIED'
                    claim.cafe.save(update_fields=['listing_status', 'updated_at'])
                    from cafes.models import BusinessStatusHistory
                    BusinessStatusHistory.objects.create(
                        cafe=claim.cafe,
                        previous_status='CLAIMED',
                        new_status='UNVERIFIED',
                        changed_by=request.user,
                        reason=rejection_reason or f'Ownership claim #{claim.id} rejected',
                    )

                create_notification(
                    recipient=claim.claimant,
                    cafe=claim.cafe,
                    notification_type='claim_rejected',
                    title=f'Ownership Claim Rejected: {claim.cafe.name}',
                    message=rejection_reason or 'Your ownership claim could not be verified.',
                    action_url='/business/claim',
                )

                AuditLog.objects.create(
                    actor_user=request.user,
                    action='reject_business_claim',
                    entity_type='BusinessClaim',
                    entity_id=str(claim.id),
                    details={'cafe_name': claim.cafe.name, 'reason': rejection_reason}
                )

        return Response(BusinessClaimSerializer(claim).data)


class AdminReviewModerationView(views.APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request, pk):
        review = get_object_or_404(Review, pk=pk)
        status_action = request.data.get('moderation_status') # published, rejected, flagged

        if status_action not in dict(Review.MODERATION_CHOICES):
            return Response({'error': 'Invalid moderation status.'}, status=status.HTTP_400_BAD_REQUEST)

        review.moderation_status = status_action
        review.save()

        AuditLog.objects.create(
            actor_user=request.user,
            action='moderate_review',
            entity_type='Review',
            entity_id=str(review.id),
            details={'cafe_name': review.cafe.name, 'new_status': status_action}
        )

        from reviews.serializers import ReviewSerializer
        return Response(ReviewSerializer(review).data)


class AdminReportsListView(generics.ListAPIView):
    permission_classes = [permissions.IsAdminUser]
    from reviews.serializers import ReviewReportSerializer
    serializer_class = ReviewReportSerializer
    queryset = ReviewReport.objects.all().select_related('review', 'reporter', 'review__cafe').order_by('-created_at')


class AdminReportResolveView(views.APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request, pk):
        report = get_object_or_404(ReviewReport, pk=pk)
        resolution = request.data.get('status', 'action_taken')
        if resolution not in dict(ReviewReport.STATUS_CHOICES):
            return Response({'error': 'Invalid report resolution status.'}, status=status.HTTP_400_BAD_REQUEST)
        report.status = resolution
        report.save()
        return Response({'status': report.status, 'message': 'Report resolution updated.'})


class AdminCSVImportView(views.APIView):
    """
    Bulk imports cafes from CSV with:
    - Dry run option
    - Column validation (name, address, city, district, latitude, longitude, price_range)
    - Coordinate range validation
    - Duplicate detection
    - Detailed error log without silent discarding
    """
    permission_classes = [permissions.IsAdminUser]

    def post(self, request):
        dry_run = str(request.data.get('dry_run', 'false')).lower() in ('true', '1')
        csv_file = request.FILES.get('file')
        raw_text = request.data.get('csv_text')

        if not csv_file and not raw_text:
            return Response({'error': 'Please provide either a CSV file upload or csv_text string.'}, status=status.HTTP_400_BAD_REQUEST)

        max_csv_bytes = 2 * 1024 * 1024
        if csv_file:
            if getattr(csv_file, 'size', 0) > max_csv_bytes:
                return Response({'error': 'CSV file exceeds maximum allowed size (2 MB).'}, status=status.HTTP_400_BAD_REQUEST)
            content = csv_file.read().decode('utf-8-sig', errors='replace')
        else:
            if len(str(raw_text).encode('utf-8')) > max_csv_bytes:
                return Response({'error': 'CSV text exceeds maximum allowed size (2 MB).'}, status=status.HTTP_400_BAD_REQUEST)
            content = raw_text

        reader = csv.DictReader(io.StringIO(content))
        if not reader.fieldnames:
            return Response({'error': 'CSV has no header row.'}, status=status.HTTP_400_BAD_REQUEST)

        required_columns = {'name', 'address', 'city', 'latitude', 'longitude'}
        missing_columns = required_columns - set(col.strip().lower() for col in reader.fieldnames)
        if missing_columns:
            return Response({
                'error': f'Missing required columns: {", ".join(missing_columns)}',
                'required_columns': list(required_columns),
                'found_columns': reader.fieldnames
            }, status=status.HTTP_400_BAD_REQUEST)

        processed = 0
        created_count = 0
        errors = []
        rows_to_create = []

        for row_idx, row in enumerate(reader, start=2): # Line 2 is first data row
            processed += 1
            clean_row = {k.strip().lower(): (v.strip() if v else '') for k, v in row.items()}
            
            name = clean_row.get('name')
            address = clean_row.get('address')
            city = clean_row.get('city')
            district = clean_row.get('district', 'Jhapa') or 'Jhapa'
            lat_str = clean_row.get('latitude')
            lng_str = clean_row.get('longitude')
            price_range = clean_row.get('price_range', 'moderate').lower() or 'moderate'
            phone = clean_row.get('phone', '')
            tagline = clean_row.get('tagline', '')
            description = clean_row.get('description', '') or f"A delightful cafe located at {address}, {city}."
            is_sample = str(clean_row.get('is_sample_data', 'false')).lower() in ('true', '1')

            # Validation
            if not name:
                errors.append({'row': row_idx, 'error': 'Missing cafe name.'})
                continue
            if not address:
                errors.append({'row': row_idx, 'error': f"Missing address for '{name}'."})
                continue
            if not city:
                errors.append({'row': row_idx, 'error': f"Missing city for '{name}'."})
                continue

            try:
                lat = float(lat_str)
                lng = float(lng_str)
                if not (-90 <= lat <= 90) or not (-180 <= lng <= 180):
                    errors.append({'row': row_idx, 'error': f"Coordinates out of range: ({lat}, {lng}) for '{name}'."})
                    continue
            except (ValueError, TypeError):
                errors.append({'row': row_idx, 'error': f"Invalid numeric latitude/longitude for '{name}': {lat_str}, {lng_str}."})
                continue

            if price_range not in ('budget', 'moderate', 'premium'):
                price_range = 'moderate'

            # Duplicate check using multi-signal detection (phone, name+city+address, or name+geo)
            dups = Cafe.find_potential_duplicates(
                name=name, city=city, address=address, phone=phone, latitude=lat, longitude=lng
            )
            if dups.exists():
                errors.append({'row': row_idx, 'error': f"Duplicate business: '{name}' already exists in '{city}'."})
                continue

            valid_types = dict(Cafe.BUSINESS_TYPE_CHOICES)
            b_type = clean_row.get('business_type', 'cafe').lower() or 'cafe'
            if b_type not in valid_types:
                b_type = 'cafe'

            valid_sources = dict(Cafe.DATA_SOURCE_CHOICES)
            d_source = clean_row.get('data_source', 'public_directory').lower() or 'public_directory'
            if d_source not in valid_sources:
                d_source = 'public_directory'

            ward_raw = clean_row.get('ward_number', '')
            ward_num = int(ward_raw) if ward_raw.isdigit() and 1 <= int(ward_raw) <= 35 else None

            rows_to_create.append({
                'name': name,
                'address': address,
                'city': city,
                'district': district,
                'municipality': clean_row.get('municipality', ''),
                'ward_number': ward_num,
                'business_type': b_type,
                'subcategory': clean_row.get('subcategory', ''),
                'latitude': lat,
                'longitude': lng,
                'price_range': price_range,
                'phone': phone,
                'email': clean_row.get('email', ''),
                'website': clean_row.get('website', ''),
                'social_facebook': clean_row.get('social_facebook', ''),
                'social_instagram': clean_row.get('social_instagram', ''),
                'data_source': d_source,
                'tagline': tagline,
                'description': description,
                'is_sample_data': is_sample
            })

        if not dry_run and rows_to_create:
            with transaction.atomic():
                for item in rows_to_create:
                    location, _ = Location.objects.get_or_create(
                        city=item['city'],
                        district=item['district'],
                        defaults={'country': 'Nepal', 'province': 'Koshi Province'}
                    )
                    Cafe.objects.create(
                        name=item['name'],
                        address=item['address'],
                        municipality=item['municipality'],
                        ward_number=item['ward_number'],
                        business_type=item['business_type'],
                        subcategory=item['subcategory'],
                        location=location,
                        latitude=item['latitude'],
                        longitude=item['longitude'],
                        price_range=item['price_range'],
                        phone=item['phone'],
                        email=item['email'],
                        website=item['website'],
                        social_facebook=item['social_facebook'],
                        social_instagram=item['social_instagram'],
                        data_source=item['data_source'],
                        tagline=item['tagline'],
                        description=item['description'],
                        listing_status='UNVERIFIED',
                        verification_status='unverified',
                        publication_status='published',
                        is_sample_data=item['is_sample_data'],
                        source='CSV Admin Import'
                    )
                    created_count += 1

                AuditLog.objects.create(
                    actor_user=request.user,
                    action='csv_bulk_import',
                    entity_type='Cafe',
                    entity_id=f"count:{created_count}",
                    details={'processed': processed, 'created': created_count, 'errors_count': len(errors)}
                )

        return Response({
            'dry_run': dry_run,
            'total_rows_processed': processed,
            'valid_rows': len(rows_to_create),
            'records_created': created_count if not dry_run else 0,
            'errors': errors,
            'summary': f"Processed {processed} rows: {len(rows_to_create)} valid, {len(errors)} errors. {'Dry run completed (no changes committed).' if dry_run else f'{created_count} cafes created.'}"
        })
