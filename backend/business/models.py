from django.db import models
from core.models import User
from cafes.models import Cafe


class BusinessClaim(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Pending Administrator Review'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    )

    cafe = models.ForeignKey(Cafe, on_delete=models.CASCADE, related_name='claims')
    claimant = models.ForeignKey(User, on_delete=models.CASCADE, related_name='business_claims')
    business_role = models.CharField(max_length=50, default='Owner / Founder')
    contact_phone = models.CharField(max_length=30)
    contact_email = models.EmailField()
    evidence_reference = models.TextField(
        help_text="PAN/VAT registration number, municipality permit reference, or authorization details."
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    reviewed_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='reviewed_claims'
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    admin_notes = models.TextField(blank=True)
    rejection_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Claim for {self.cafe.name} by {self.claimant.username} ({self.get_status_display()})"


class BusinessMembership(models.Model):
    ROLE_CHOICES = (
        ('owner', 'Owner / Founder'),
        ('manager', 'Cafe Manager'),
        ('staff', 'Staff Member'),
    )

    cafe = models.ForeignKey(Cafe, on_delete=models.CASCADE, related_name='memberships')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='business_memberships')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='owner')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('cafe', 'user')
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.username} - {self.get_role_display()} at {self.cafe.name}"


class SubscriptionPlan(models.Model):
    PERIOD_CHOICES = (
        ('monthly', 'Monthly'),
        ('yearly', 'Yearly'),
        ('custom', 'Custom'),
    )

    name = models.CharField(max_length=100)
    code = models.CharField(max_length=50, unique=True)
    description = models.TextField(blank=True, default='')
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    currency = models.CharField(max_length=10, default='NPR')
    billing_period = models.CharField(max_length=20, choices=PERIOD_CHOICES, default='monthly')
    duration_days = models.PositiveIntegerField(default=30)
    features = models.JSONField(default=list, help_text="List of feature bullet points")
    default_privileges = models.JSONField(
        default=dict,
        blank=True,
        help_text="Structured entitlement defaults for this plan."
    )
    is_active = models.BooleanField(default=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['display_order', 'price']

    def __str__(self):
        return f"{self.name} - NPR {self.price}/{self.billing_period}"


class PlanFeature(models.Model):
    plan = models.ForeignKey(SubscriptionPlan, on_delete=models.CASCADE, related_name='plan_features')
    feature_key = models.CharField(max_length=80)
    label = models.CharField(max_length=150)
    value_json = models.JSONField(default=dict)
    is_enabled = models.BooleanField(default=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ('plan', 'feature_key')
        ordering = ['display_order', 'id']

    def __str__(self):
        return f"{self.plan.code}:{self.feature_key}"


class Subscription(models.Model):
    STATUS_CHOICES = (
        ('active', 'Active'),
        ('pending_payment', 'Payment Inquiry Pending'),
        ('expired', 'Expired'),
        ('cancelled', 'Cancelled'),
        ('suspended', 'Suspended'),
    )

    cafe = models.ForeignKey(Cafe, on_delete=models.CASCADE, related_name='subscriptions')
    plan = models.ForeignKey(SubscriptionPlan, on_delete=models.PROTECT, related_name='subscriptions')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending_payment')
    started_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    duration_days = models.PositiveIntegerField(default=30)
    payment_reference = models.CharField(max_length=150, blank=True)
    is_active = models.BooleanField(default=False)
    privileges_snapshot = models.JSONField(default=dict, blank=True)
    terms_snapshot = models.JSONField(default=dict, blank=True)
    privilege_overrides = models.JSONField(default=dict, blank=True)
    cancel_at_period_end = models.BooleanField(default=False)
    cancellation_reason = models.TextField(blank=True, default='')
    cancelled_at = models.DateTimeField(null=True, blank=True)
    suspended_at = models.DateTimeField(null=True, blank=True)
    suspension_reason = models.TextField(blank=True, default='')
    assigned_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_subscriptions'
    )
    notes = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['cafe', 'is_active', 'status']),
            models.Index(fields=['status', 'ends_at']),
        ]

    def __str__(self):
        return f"{self.cafe.name} - {self.plan.name} ({self.get_status_display()})"


class SubscriptionRequest(models.Model):
    REQUEST_TYPE_CHOICES = (
        ('new', 'New Subscription'),
        ('upgrade', 'Plan Upgrade'),
        ('downgrade', 'Plan Downgrade'),
        ('renewal', 'Renewal'),
        ('cancellation', 'Cancellation'),
    )
    STATUS_CHOICES = (
        ('PENDING', 'Pending'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
        ('CANCELLED', 'Cancelled'),
    )

    request_reference = models.CharField(max_length=80, unique=True, db_index=True)
    cafe = models.ForeignKey(Cafe, on_delete=models.CASCADE, related_name='subscription_requests')
    requested_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='subscription_requests')
    plan = models.ForeignKey(SubscriptionPlan, on_delete=models.PROTECT, related_name='requests')
    target_subscription = models.ForeignKey(
        Subscription, on_delete=models.SET_NULL, null=True, blank=True, related_name='requests'
    )
    request_type = models.CharField(max_length=20, choices=REQUEST_TYPE_CHOICES, default='new')
    amount_npr = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    duration_days = models.PositiveIntegerField(default=30)
    payment_method = models.CharField(max_length=100, blank=True, default='')
    payment_reference = models.CharField(max_length=150, blank=True, default='')
    reason = models.TextField(blank=True, default='')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING', db_index=True)
    rejection_reason = models.TextField(blank=True, default='')
    admin_notes = models.TextField(blank=True, default='')
    reviewed_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='reviewed_subscription_requests'
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['cafe', 'status', 'request_type']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['cafe'], condition=models.Q(status='PENDING'),
                name='one_pending_subscription_request_per_cafe',
            ),
        ]

    def __str__(self):
        return f"{self.request_reference} ({self.cafe.cafe_code or self.cafe_id} - {self.status})"


class SubscriptionPayment(models.Model):
    VERIFICATION_STATUS_CHOICES = (
        ('PENDING', 'Pending Verification'),
        ('VERIFIED', 'Verified'),
        ('FAILED', 'Failed / Unmatched'),
        ('REFUNDED', 'Refunded'),
    )

    cafe = models.ForeignKey(Cafe, on_delete=models.CASCADE, related_name='subscription_payments')
    subscription = models.ForeignKey(
        Subscription, on_delete=models.SET_NULL, null=True, blank=True, related_name='payments'
    )
    request = models.ForeignKey(
        SubscriptionRequest, on_delete=models.SET_NULL, null=True, blank=True, related_name='payments'
    )
    amount_npr = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    currency = models.CharField(max_length=10, default='NPR')
    payment_method = models.CharField(max_length=100, blank=True, default='')
    payment_reference = models.CharField(max_length=150, blank=True, default='')
    verification_status = models.CharField(
        max_length=20, choices=VERIFICATION_STATUS_CHOICES, default='PENDING', db_index=True
    )
    verified_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='verified_subscription_payments'
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Payment {self.payment_reference or self.id} - NPR {self.amount_npr} ({self.verification_status})"


class SubscriptionHistory(models.Model):
    cafe = models.ForeignKey(Cafe, on_delete=models.CASCADE, related_name='subscription_history')
    subscription = models.ForeignKey(
        Subscription, on_delete=models.SET_NULL, null=True, blank=True, related_name='history_entries'
    )
    actor = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name='subscription_history_actions'
    )
    action = models.CharField(max_length=50, db_index=True)
    from_plan_code = models.CharField(max_length=50, blank=True, default='')
    to_plan_code = models.CharField(max_length=50, blank=True, default='')
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.cafe.cafe_code or self.cafe_id} - {self.action}"


class Notification(models.Model):
    CHANNEL_CHOICES = (
        ('in_app', 'In-App'),
        ('email', 'Email'),
        ('both', 'In-App & Email'),
    )

    recipient = models.ForeignKey(
        User, on_delete=models.CASCADE, null=True, blank=True, related_name='notifications'
    )
    is_admin_notification = models.BooleanField(default=False, db_index=True)
    cafe = models.ForeignKey(
        Cafe, on_delete=models.CASCADE, null=True, blank=True, related_name='notifications'
    )
    subscription = models.ForeignKey(
        Subscription, on_delete=models.SET_NULL, null=True, blank=True, related_name='notifications'
    )
    notification_type = models.CharField(max_length=60, db_index=True)
    title = models.CharField(max_length=200)
    message = models.TextField()
    action_url = models.CharField(max_length=255, blank=True, default='')
    is_read = models.BooleanField(default=False, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)
    delivery_channel = models.CharField(max_length=20, choices=CHANNEL_CHOICES, default='in_app')
    email_sent = models.BooleanField(default=False)
    email_sent_at = models.DateTimeField(null=True, blank=True)
    email_attempts = models.PositiveSmallIntegerField(default=0)
    email_last_attempt_at = models.DateTimeField(null=True, blank=True)
    dedupe_key = models.CharField(max_length=160, unique=True, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['recipient', 'is_read', 'created_at']),
            models.Index(fields=['is_admin_notification', 'is_read', 'created_at']),
        ]

    def __str__(self):
        target = 'ADMIN' if self.is_admin_notification else (self.recipient.username if self.recipient else 'ALL')
        return f"[{target}] {self.title}"


class Promotion(models.Model):
    STATUS_CHOICES = (
        ('draft', 'Draft'),
        ('pending_approval', 'Pending Approval'),
        ('active', 'Active Campaign'),
        ('expired', 'Expired'),
        ('rejected', 'Rejected'),
    )

    cafe = models.ForeignKey(Cafe, on_delete=models.CASCADE, related_name='promotions')
    title = models.CharField(max_length=200)
    description = models.TextField()
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    is_sponsored = models.BooleanField(
        default=False,
        help_text="If true, displays with explicit 'Sponsored Placement' badge per advertising standards."
    )
    banner_url = models.URLField(max_length=500, blank=True)
    banner_public_id = models.CharField(max_length=255, blank=True, default='')
    discount_percentage = models.PositiveIntegerField(null=True, blank=True)
    terms = models.TextField(blank=True)
    click_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        sponsor_badge = " [SPONSORED]" if self.is_sponsored else ""
        return f"{self.title} - {self.cafe.name}{sponsor_badge} ({self.get_status_display()})"
