import logging
from datetime import timedelta
from zoneinfo import ZoneInfo
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from cafes.models import Cafe
from core.models import AuditLog
from .models import (
    BusinessMembership,
    Notification,
    Subscription,
    SubscriptionHistory,
    SubscriptionPayment,
    SubscriptionPlan,
)

logger = logging.getLogger(__name__)
KATHMANDU_TZ = ZoneInfo('Asia/Kathmandu')

PRIVILEGE_KEYS = [
    'featured_listing',
    'premium_badge',
    'homepage_promotion',
    'advanced_analytics',
    'photo_gallery_limit',
    'priority_support',
    'promotional_banner',
    'menu_editor',
    'review_reply',
    'directions_boost',
]

FREE_BASELINE_PRIVILEGES = {
    'featured_listing': False,
    'premium_badge': False,
    'homepage_promotion': False,
    'advanced_analytics': False,
    'photo_gallery_limit': 3,
    'priority_support': False,
    'promotional_banner': False,
    'menu_editor': False,
    'review_reply': False,
    'directions_boost': False,
}

DEFAULT_PLAN_PRIVILEGES = {
    'free': dict(FREE_BASELINE_PRIVILEGES),
    'featured': {
        'featured_listing': True,
        'premium_badge': False,
        'homepage_promotion': False,
        'advanced_analytics': False,
        'photo_gallery_limit': 10,
        'priority_support': False,
        'promotional_banner': False,
        'menu_editor': False,
        'review_reply': False,
        'directions_boost': True,
    },
    'premium': {
        'featured_listing': True,
        'premium_badge': True,
        'homepage_promotion': False,
        'advanced_analytics': True,
        'photo_gallery_limit': 25,
        'priority_support': False,
        'promotional_banner': True,
        'menu_editor': True,
        'review_reply': True,
        'directions_boost': True,
    },
    'business_plus': {
        'featured_listing': True,
        'premium_badge': True,
        'homepage_promotion': True,
        'advanced_analytics': True,
        'photo_gallery_limit': 50,
        'priority_support': True,
        'promotional_banner': True,
        'menu_editor': True,
        'review_reply': True,
        'directions_boost': True,
    },
}


def get_plan_default_privileges(plan: SubscriptionPlan) -> dict:
    base = dict(DEFAULT_PLAN_PRIVILEGES.get(plan.code, FREE_BASELINE_PRIVILEGES))
    if isinstance(plan.default_privileges, dict):
        for k, v in plan.default_privileges.items():
            if k in base:
                base[k] = v
    for pf in plan.plan_features.filter(is_enabled=True):
        if pf.feature_key in base:
            base[pf.feature_key] = pf.value_json
    return base


def _to_kathmandu_date(dt):
    if not dt:
        return None
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt, timezone.utc)
    return dt.astimezone(KATHMANDU_TZ).date()


def get_cafe_entitlements(cafe_id: int) -> dict:
    """
    Centralized entitlement engine.
    Dynamically computes effective privileges from active subscription,
    plan snapshot, admin overrides, status, and Asia/Kathmandu expiry boundary.
    """
    cafe = Cafe.objects.filter(pk=cafe_id).only('id', 'cafe_code', 'name').first()
    if not cafe:
        return {
            'cafe_id': cafe_id,
            'cafe_code': None,
            'plan_code': 'free',
            'plan_name': 'Free Explorer',
            'subscription_id': None,
            'status': 'none',
            'is_active': False,
            'started_at': None,
            'ends_at': None,
            'remaining_days': None,
            'cancel_at_period_end': False,
            'privileges': dict(FREE_BASELINE_PRIVILEGES),
            'overrides': {},
        }

    now = timezone.now()
    active_sub = (
        Subscription.objects.filter(cafe_id=cafe_id, is_active=True, status='active')
        .select_related('plan')
        .order_by('-started_at', '-created_at')
        .first()
    )

    if not active_sub:
        latest_sub = (
            Subscription.objects.filter(cafe_id=cafe_id)
            .select_related('plan')
            .order_by('-created_at')
            .first()
        )
        return {
            'cafe_id': cafe.id,
            'cafe_code': cafe.cafe_code,
            'plan_code': 'free',
            'plan_name': 'Free Explorer',
            'subscription_id': latest_sub.id if latest_sub else None,
            'status': latest_sub.status if latest_sub else 'free',
            'is_active': False,
            'started_at': latest_sub.started_at if latest_sub else None,
            'ends_at': latest_sub.ends_at if latest_sub else None,
            'remaining_days': 0 if latest_sub and latest_sub.ends_at else None,
            'cancel_at_period_end': bool(latest_sub.cancel_at_period_end) if latest_sub else False,
            'privileges': dict(FREE_BASELINE_PRIVILEGES),
            'overrides': {},
        }

    if active_sub.started_at and active_sub.started_at > now:
        return {
            'cafe_id': cafe.id,
            'cafe_code': cafe.cafe_code,
            'plan_code': 'free',
            'plan_name': 'Free Explorer',
            'subscription_id': active_sub.id,
            'status': 'scheduled',
            'is_active': False,
            'started_at': active_sub.started_at,
            'ends_at': active_sub.ends_at,
            'remaining_days': max(0, (_to_kathmandu_date(active_sub.ends_at) - _to_kathmandu_date(now)).days) if active_sub.ends_at else None,
            'cancel_at_period_end': active_sub.cancel_at_period_end,
            'privileges': dict(FREE_BASELINE_PRIVILEGES),
            'overrides': {},
        }

    # Check expiry boundary
    if active_sub.ends_at and active_sub.ends_at <= now:
        return {
            'cafe_id': cafe.id,
            'cafe_code': cafe.cafe_code,
            'plan_code': 'free',
            'plan_name': 'Free Explorer',
            'subscription_id': active_sub.id,
            'status': 'expired',
            'is_active': False,
            'started_at': active_sub.started_at,
            'ends_at': active_sub.ends_at,
            'remaining_days': 0,
            'cancel_at_period_end': active_sub.cancel_at_period_end,
            'privileges': dict(FREE_BASELINE_PRIVILEGES),
            'overrides': {},
        }

    # Merge plan snapshot + admin overrides
    effective = dict(FREE_BASELINE_PRIVILEGES)
    snapshot = active_sub.privileges_snapshot or get_plan_default_privileges(active_sub.plan)
    if isinstance(snapshot, dict):
        for k, v in snapshot.items():
            if k in effective:
                effective[k] = v

    overrides = active_sub.privilege_overrides if isinstance(active_sub.privilege_overrides, dict) else {}
    for k, v in overrides.items():
        if k in effective:
            effective[k] = v

    remaining_days = None
    if active_sub.ends_at:
        today_npt = _to_kathmandu_date(now)
        end_npt = _to_kathmandu_date(active_sub.ends_at)
        remaining_days = max(0, (end_npt - today_npt).days)

    return {
        'cafe_id': cafe.id,
        'cafe_code': cafe.cafe_code,
        'plan_code': active_sub.plan.code,
        'plan_name': active_sub.plan.name,
        'subscription_id': active_sub.id,
        'status': active_sub.status,
        'is_active': True,
        'started_at': active_sub.started_at,
        'ends_at': active_sub.ends_at,
        'remaining_days': remaining_days,
        'cancel_at_period_end': active_sub.cancel_at_period_end,
        'privileges': effective,
        'overrides': overrides,
    }


def record_subscription_history(
    cafe: Cafe,
    action: str,
    actor=None,
    subscription: Subscription = None,
    from_plan_code: str = '',
    to_plan_code: str = '',
    details: dict = None,
) -> SubscriptionHistory:
    return SubscriptionHistory.objects.create(
        cafe=cafe,
        subscription=subscription,
        actor=actor,
        action=action,
        from_plan_code=from_plan_code or '',
        to_plan_code=to_plan_code or '',
        details=details or {},
    )


def _send_notification_email(recipient_email: str, subject: str, message: str) -> bool:
    if not recipient_email:
        return False
    from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', 'CafeKhoj <cafekhojnp@gmail.com>')
    try:
        mail = EmailMultiAlternatives(subject, message, from_email, [recipient_email])
        mail.send(fail_silently=False)
        return True
    except Exception as exc:
        logger.warning("Subscription email dispatch failed for %s: %s", recipient_email, exc.__class__.__name__)
        return False


def create_notification(
    *,
    notification_type: str,
    title: str,
    message: str,
    recipient=None,
    is_admin_notification: bool = False,
    cafe: Cafe = None,
    subscription: Subscription = None,
    action_url: str = '',
    send_email: bool = False,
    dedupe_key: str = None,
) -> Notification | None:
    """
    Creates an in-app Notification (and optionally sends email).
    Uses unique dedupe_key to guarantee idempotency across concurrent or repeated runs.
    """
    try:
        # Isolate expected unique-key races from any surrounding transaction.
        with transaction.atomic():
            if dedupe_key and Notification.objects.filter(dedupe_key=dedupe_key).exists():
                return None
            notif = Notification.objects.create(
                recipient=recipient,
                is_admin_notification=is_admin_notification,
                cafe=cafe,
                subscription=subscription,
                notification_type=notification_type,
                title=title[:200],
                message=message,
                action_url=action_url[:255],
                delivery_channel='both' if send_email else 'in_app',
                dedupe_key=dedupe_key,
            )
    except IntegrityError:
        return None

    if send_email and recipient and getattr(recipient, 'email', ''):
        sent = _send_notification_email(recipient.email, title, message)
        attempted_at = timezone.now()
        notif.email_attempts = 1
        notif.email_last_attempt_at = attempted_at
        update_fields = ['email_attempts', 'email_last_attempt_at']
        if sent:
            notif.email_sent = True
            notif.email_sent_at = attempted_at
            update_fields.extend(['email_sent', 'email_sent_at'])
        notif.save(update_fields=update_fields)

    return notif


def retry_pending_notification_emails(limit: int = 100) -> int:
    """Retry failed owner email deliveries at most once per hourly run, five times."""
    retry_before = timezone.now() - timedelta(hours=1)
    sent_count = 0
    with transaction.atomic():
        pending = list(Notification.objects.select_for_update(skip_locked=True, of=('self',)).filter(
            delivery_channel__in=['email', 'both'],
            email_sent=False,
            email_attempts__lt=5,
            recipient__isnull=False,
        ).exclude(recipient__email='').filter(
            Q(email_last_attempt_at__isnull=True) | Q(email_last_attempt_at__lte=retry_before)
        ).select_related('recipient')[:limit])
        for notif in pending:
            sent = _send_notification_email(notif.recipient.email, notif.title, notif.message)
            attempted_at = timezone.now()
            notif.email_attempts += 1
            notif.email_last_attempt_at = attempted_at
            fields = ['email_attempts', 'email_last_attempt_at']
            if sent:
                notif.email_sent = True
                notif.email_sent_at = attempted_at
                fields.extend(['email_sent', 'email_sent_at'])
                sent_count += 1
            notif.save(update_fields=fields)
    return sent_count


def notify_cafe_owners(
    cafe: Cafe,
    *,
    notification_type: str,
    title: str,
    message: str,
    subscription: Subscription = None,
    action_url: str = '/business/dashboard',
    send_email: bool = False,
    dedupe_prefix: str = None,
):
    owners = [
        m.user
        for m in BusinessMembership.objects.filter(cafe=cafe).select_related('user')
    ]
    if not owners and cafe.submitted_by:
        owners = [cafe.submitted_by]

    created = []
    for owner in owners:
        dkey = f"{dedupe_prefix}_u{owner.id}" if dedupe_prefix else None
        n = create_notification(
            recipient=owner,
            is_admin_notification=False,
            cafe=cafe,
            subscription=subscription,
            notification_type=notification_type,
            title=title,
            message=message,
            action_url=action_url,
            send_email=send_email,
            dedupe_key=dkey,
        )
        if n:
            created.append(n)
    return created


def assign_and_activate_subscription(
    *,
    cafe: Cafe,
    plan: SubscriptionPlan,
    admin_user,
    started_at=None,
    duration_days: int = None,
    privilege_overrides: dict = None,
    payment_reference: str = '',
    payment_method: str = 'Admin Verified Settlement',
    amount_npr=None,
    notes: str = '',
    action: str = 'assigned',
) -> Subscription:
    """
    Transactionally assigns and activates a subscription plan for a cafe.
    Preserves historical terms snapshot and logs payment, history, and notifications.
    """
    now = timezone.now()
    start_dt = started_at or now
    days = int(duration_days if duration_days is not None else (plan.duration_days or 30))
    is_free = (plan.price <= 0 or plan.code == 'free')
    ends_dt = None if is_free else (start_dt + timedelta(days=days))

    snapshot = get_plan_default_privileges(plan)
    clean_overrides = {}
    if isinstance(privilege_overrides, dict):
        for k, v in privilege_overrides.items():
            if k in snapshot:
                clean_overrides[k] = v

    with transaction.atomic():
        # Serialize assignments per cafe even before it has an active row.
        Cafe.objects.select_for_update().get(pk=cafe.pk)
        prev_active = (
            Subscription.objects.select_for_update()
            .filter(cafe=cafe, is_active=True)
            .select_related('plan')
            .first()
        )
        from_code = prev_active.plan.code if prev_active else ''
        if prev_active:
            prev_active.is_active = False
            prev_active.status = 'cancelled' if prev_active.plan.code == 'free' else 'expired'
            prev_active.save(update_fields=['is_active', 'status', 'updated_at'])

        ref = payment_reference.strip() if payment_reference else f"ADM-{cafe.cafe_code or cafe.id}-{plan.code}-{int(now.timestamp())}"

        sub = Subscription.objects.create(
            cafe=cafe,
            plan=plan,
            status='active',
            started_at=start_dt,
            ends_at=ends_dt,
            duration_days=0 if is_free else days,
            payment_reference=ref,
            is_active=True,
            privileges_snapshot=snapshot,
            terms_snapshot={
                'plan_name': plan.name,
                'plan_code': plan.code,
                'description': plan.description,
                'price_npr': str(plan.price),
                'currency': plan.currency,
                'duration_days': 0 if is_free else days,
                'features': list(plan.features or []),
                'privileges': snapshot,
            },
            privilege_overrides=clean_overrides,
            assigned_by=admin_user,
            notes=notes,
        )

        fee = amount_npr if amount_npr is not None else plan.price
        SubscriptionPayment.objects.create(
            cafe=cafe,
            subscription=sub,
            amount_npr=fee,
            currency=plan.currency or 'NPR',
            payment_method=payment_method,
            payment_reference=ref,
            verification_status='VERIFIED',
            verified_by=admin_user,
            verified_at=now,
            notes=notes,
        )

        record_subscription_history(
            cafe=cafe,
            subscription=sub,
            actor=admin_user,
            action=action,
            from_plan_code=from_code,
            to_plan_code=plan.code,
            details={
                'duration_days': sub.duration_days,
                'started_at': start_dt.isoformat(),
                'ends_at': ends_dt.isoformat() if ends_dt else None,
                'payment_reference': ref,
                'overrides': clean_overrides,
            },
        )

        AuditLog.objects.create(
            actor_user=admin_user,
            action=f'subscription_{action}',
            entity_type='Subscription',
            entity_id=str(sub.id),
            details={'cafe_code': cafe.cafe_code, 'plan': plan.code, 'overrides': clean_overrides},
        )

    expiry_str = _to_kathmandu_date(ends_dt).strftime('%d %B %Y') if ends_dt else 'Never (Always Free)'
    notify_cafe_owners(
        cafe,
        notification_type='subscription_activated',
        title=f"Subscription Activated: {plan.name}",
        message=(
            f"Your {plan.name} subscription is now active.\n\n"
            f"Cafe ID: {cafe.cafe_code or cafe.id}\n"
            f"Cafe: {cafe.name}\n"
            f"Plan: {plan.name}\n"
            f"Expiry: {expiry_str}"
        ),
        subscription=sub,
        action_url='/business/dashboard',
        send_email=True,
    )

    return sub


def process_subscriptions_lifecycle(now=None) -> dict:
    """
    Idempotent background lifecycle processor (safe for hourly Render Cron Job).
    1. Expires active subscriptions past ends_at (preserving all cafe data).
    2. Restores Free Explorer plan on expired cafes.
    3. Sends 7-day, 3-day, and 1-day upcoming expiry notifications without duplicates.
    """
    current_time = now or timezone.now()
    today_npt = _to_kathmandu_date(current_time)

    expired_count = 0
    restored_free_count = 0
    warnings_sent = 0

    free_plan, _ = SubscriptionPlan.objects.get_or_create(
        code='free',
        defaults={
            'name': 'Free Explorer',
            'price': 0,
            'billing_period': 'monthly',
            'duration_days': 0,
            'features': ['Verified public listing.', 'Basic address and map coordinates.', 'Operating hours display.', 'Standard search ranking.'],
            'default_privileges': dict(FREE_BASELINE_PRIVILEGES),
            'is_active': True,
            'display_order': 1,
        },
    )

    # 1. Process expired paid subscriptions
    expired_subs = list(
        Subscription.objects.filter(
            is_active=True,
            status='active',
            ends_at__isnull=False,
            ends_at__lte=current_time,
        ).select_related('cafe', 'plan')
    )

    for sub in expired_subs:
        with transaction.atomic():
            locked = (
                Subscription.objects.select_for_update()
                .filter(pk=sub.pk, is_active=True, status='active')
                .select_related('cafe', 'plan')
                .first()
            )
            if not locked:
                continue

            locked.status = 'expired'
            locked.is_active = False
            locked.save(update_fields=['status', 'is_active', 'updated_at'])
            expired_count += 1

            record_subscription_history(
                cafe=locked.cafe,
                subscription=locked,
                action='expired',
                from_plan_code=locked.plan.code,
                to_plan_code='free',
                details={
                    'expired_at': locked.ends_at.isoformat(),
                    'cancel_at_period_end': locked.cancel_at_period_end,
                },
            )

            # Restore Free Explorer privileges automatically
            free_sub = Subscription.objects.create(
                cafe=locked.cafe,
                plan=free_plan,
                status='active',
                started_at=current_time,
                ends_at=None,
                duration_days=0,
                payment_reference=f"FREE-RESTORE-{locked.cafe.cafe_code or locked.cafe.id}-{int(current_time.timestamp())}",
                is_active=True,
                privileges_snapshot=get_plan_default_privileges(free_plan),
            )
            restored_free_count += 1

            record_subscription_history(
                cafe=locked.cafe,
                subscription=free_sub,
                action='free_restored',
                from_plan_code=locked.plan.code,
                to_plan_code='free',
                details={'reason': 'Automatic Free Explorer restoration upon expiry'},
            )

        expiry_str = _to_kathmandu_date(locked.ends_at).strftime('%d %B %Y')
        owner_notifs = notify_cafe_owners(
            locked.cafe,
            notification_type='subscription_expired',
            title=f"Subscription Expired: {locked.plan.name}",
            message=(
                f"Your {locked.plan.name} subscription has expired and Free Explorer has been restored.\n\n"
                f"Cafe ID: {locked.cafe.cafe_code or locked.cafe.id}\n"
                f"Plan: {locked.plan.name}\n"
                f"Expired On: {expiry_str}\n\n"
                f"Renew Subscription to restore paid privileges."
            ),
            subscription=locked,
            action_url='/business/billing',
            send_email=True,
            dedupe_prefix=f"expired_{locked.id}",
        )
        admin_notif = create_notification(
            is_admin_notification=True,
            cafe=locked.cafe,
            subscription=locked,
            notification_type='subscription_expired',
            title=f"Subscription Expired ({locked.cafe.cafe_code or locked.cafe.id})",
            message=f"{locked.cafe.name} ({locked.cafe.cafe_code}) {locked.plan.name} expired on {expiry_str}. Free Explorer restored.",
            action_url='/admin',
            dedupe_key=f"admin_expired_{locked.id}",
        )
        if owner_notifs or admin_notif:
            warnings_sent += 1

    # 2. Upcoming expiry reminders (7, 3, 1 days before expiry in Asia/Kathmandu)
    upcoming_subs = (
        Subscription.objects.filter(
            is_active=True,
            status='active',
            ends_at__isnull=False,
            ends_at__gt=current_time,
        )
        .select_related('cafe', 'plan')
    )

    for sub in upcoming_subs:
        end_npt = _to_kathmandu_date(sub.ends_at)
        days_left = (end_npt - today_npt).days
        if days_left in (7, 3, 1):
            expiry_str = end_npt.strftime('%d %B %Y')
            dedupe_base = f"expiry_warn_{sub.id}_{days_left}d_{end_npt.isoformat()}"
            owner_notifs = notify_cafe_owners(
                sub.cafe,
                notification_type='subscription_expiring',
                title=f"Your {sub.plan.name} subscription is expiring in {days_left} day{'s' if days_left != 1 else ''}",
                message=(
                    f"Your {sub.plan.name} subscription is expiring soon.\n\n"
                    f"Cafe ID: {sub.cafe.cafe_code or sub.cafe.id}\n"
                    f"Plan: {sub.plan.name}\n"
                    f"Expiry: {expiry_str}\n\n"
                    f"Renew your subscription to continue enjoying premium privileges, or cancel before expiry."
                ),
                subscription=sub,
                action_url='/business/billing',
                send_email=True,
                dedupe_prefix=dedupe_base,
            )
            admin_notif = create_notification(
                is_admin_notification=True,
                cafe=sub.cafe,
                subscription=sub,
                notification_type='subscription_expiring',
                title=f"Expiring in {days_left}d: {sub.cafe.cafe_code or sub.cafe.id} ({sub.plan.name})",
                message=f"{sub.cafe.name} ({sub.cafe.cafe_code}) expires on {expiry_str}.",
                action_url='/admin',
                dedupe_key=f"admin_{dedupe_base}",
            )
            if owner_notifs or admin_notif:
                warnings_sent += 1

    emails_retried = retry_pending_notification_emails()
    return {
        'processed_at': current_time.isoformat(),
        'expired_count': expired_count,
        'restored_free_count': restored_free_count,
        'notifications_created': warnings_sent,
        'emails_retried': emails_retried,
    }
