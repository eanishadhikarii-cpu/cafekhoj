from rest_framework import serializers
from .models import (
    BusinessClaim,
    BusinessMembership,
    Notification,
    PlanFeature,
    Promotion,
    Subscription,
    SubscriptionHistory,
    SubscriptionPayment,
    SubscriptionPlan,
    SubscriptionRequest,
)
from .entitlements import get_cafe_entitlements, get_plan_default_privileges
from cafes.serializers import CafeListSerializer


class BusinessClaimSerializer(serializers.ModelSerializer):
    cafe_name = serializers.CharField(source='cafe.name', read_only=True)
    cafe_code = serializers.CharField(source='cafe.cafe_code', read_only=True)
    claimant_username = serializers.CharField(source='claimant.username', read_only=True)

    class Meta:
        model = BusinessClaim
        fields = [
            'id', 'cafe', 'cafe_code', 'cafe_name', 'claimant', 'claimant_username', 'business_role',
            'contact_phone', 'contact_email', 'evidence_reference', 'status',
            'reviewed_by', 'reviewed_at', 'admin_notes', 'rejection_reason', 'created_at'
        ]
        read_only_fields = ['id', 'claimant', 'status', 'reviewed_by', 'reviewed_at', 'admin_notes', 'rejection_reason', 'created_at']


class BusinessMembershipSerializer(serializers.ModelSerializer):
    cafe = CafeListSerializer(read_only=True)

    class Meta:
        model = BusinessMembership
        fields = ['id', 'cafe', 'role', 'created_at']


class PlanFeatureSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlanFeature
        fields = ['id', 'feature_key', 'label', 'value_json', 'is_enabled', 'display_order']


class SubscriptionPlanSerializer(serializers.ModelSerializer):
    plan_features = PlanFeatureSerializer(many=True, read_only=True)
    effective_privileges = serializers.SerializerMethodField()

    class Meta:
        model = SubscriptionPlan
        fields = [
            'id', 'name', 'code', 'description', 'price', 'currency',
            'billing_period', 'duration_days', 'features', 'default_privileges',
            'effective_privileges', 'plan_features', 'is_active', 'display_order'
        ]

    def get_effective_privileges(self, obj):
        return get_plan_default_privileges(obj)


class SubscriptionSerializer(serializers.ModelSerializer):
    plan = SubscriptionPlanSerializer(read_only=True)
    plan_id = serializers.PrimaryKeyRelatedField(
        queryset=SubscriptionPlan.objects.all(), source='plan', write_only=True
    )
    cafe_name = serializers.CharField(source='cafe.name', read_only=True)
    cafe_code = serializers.CharField(source='cafe.cafe_code', read_only=True)
    remaining_days = serializers.SerializerMethodField()
    effective_privileges = serializers.SerializerMethodField()

    class Meta:
        model = Subscription
        fields = [
            'id', 'cafe', 'cafe_code', 'cafe_name', 'plan', 'plan_id', 'status',
            'started_at', 'ends_at', 'duration_days', 'remaining_days',
            'payment_reference', 'is_active', 'privileges_snapshot',
            'terms_snapshot', 'privilege_overrides', 'effective_privileges',
            'cancel_at_period_end', 'cancellation_reason', 'cancelled_at',
            'suspended_at', 'suspension_reason', 'notes', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'started_at', 'ends_at', 'is_active', 'created_at', 'updated_at']

    def get_remaining_days(self, obj):
        if not obj.is_active or obj.status != 'active' or not obj.ends_at:
            return None
        ent = get_cafe_entitlements(obj.cafe_id)
        return ent.get('remaining_days')

    def get_effective_privileges(self, obj):
        # Report current backend entitlements for this cafe. Historical plan
        # benefits remain available separately in privileges_snapshot.
        return get_cafe_entitlements(obj.cafe_id).get('privileges')


class SubscriptionRequestSerializer(serializers.ModelSerializer):
    cafe_name = serializers.CharField(source='cafe.name', read_only=True)
    cafe_code = serializers.CharField(source='cafe.cafe_code', read_only=True)
    plan_name = serializers.CharField(source='plan.name', read_only=True)
    plan_code = serializers.CharField(source='plan.code', read_only=True)
    owner_username = serializers.CharField(source='requested_by.username', read_only=True)
    owner_email = serializers.CharField(source='requested_by.email', read_only=True)
    reviewed_by_username = serializers.CharField(source='reviewed_by.username', read_only=True)

    class Meta:
        model = SubscriptionRequest
        fields = [
            'id', 'request_reference', 'cafe', 'cafe_code', 'cafe_name',
            'requested_by', 'owner_username', 'owner_email',
            'plan', 'plan_code', 'plan_name', 'target_subscription',
            'request_type', 'amount_npr', 'duration_days',
            'payment_method', 'payment_reference', 'reason', 'status',
            'rejection_reason', 'admin_notes', 'reviewed_by', 'reviewed_by_username',
            'reviewed_at', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'request_reference', 'requested_by', 'status',
            'rejection_reason', 'admin_notes', 'reviewed_by', 'reviewed_at',
            'created_at', 'updated_at'
        ]


class SubscriptionPaymentSerializer(serializers.ModelSerializer):
    cafe_code = serializers.CharField(source='cafe.cafe_code', read_only=True)
    cafe_name = serializers.CharField(source='cafe.name', read_only=True)

    class Meta:
        model = SubscriptionPayment
        fields = [
            'id', 'cafe', 'cafe_code', 'cafe_name', 'subscription', 'request',
            'amount_npr', 'currency', 'payment_method', 'payment_reference',
            'verification_status', 'verified_by', 'verified_at', 'notes', 'created_at'
        ]


class SubscriptionHistorySerializer(serializers.ModelSerializer):
    cafe_code = serializers.CharField(source='cafe.cafe_code', read_only=True)
    cafe_name = serializers.CharField(source='cafe.name', read_only=True)
    actor_username = serializers.CharField(source='actor.username', read_only=True)

    class Meta:
        model = SubscriptionHistory
        fields = [
            'id', 'cafe', 'cafe_code', 'cafe_name', 'subscription',
            'actor', 'actor_username', 'action', 'from_plan_code',
            'to_plan_code', 'details', 'created_at'
        ]


class NotificationSerializer(serializers.ModelSerializer):
    cafe_code = serializers.CharField(source='cafe.cafe_code', read_only=True)
    cafe_name = serializers.CharField(source='cafe.name', read_only=True)

    class Meta:
        model = Notification
        fields = [
            'id', 'recipient', 'is_admin_notification', 'cafe', 'cafe_code', 'cafe_name',
            'subscription', 'notification_type', 'title', 'message', 'action_url',
            'is_read', 'read_at', 'delivery_channel', 'email_sent', 'email_sent_at',
            'email_attempts', 'email_last_attempt_at', 'created_at'
        ]


class PromotionSerializer(serializers.ModelSerializer):
    cafe_name = serializers.CharField(source='cafe.name', read_only=True)
    cafe_code = serializers.CharField(source='cafe.cafe_code', read_only=True)

    class Meta:
        model = Promotion
        fields = [
            'id', 'cafe', 'cafe_code', 'cafe_name', 'title', 'description', 'start_at', 'end_at',
            'status', 'is_sponsored', 'banner_url', 'banner_public_id', 'discount_percentage', 'terms',
            'click_count', 'created_at'
        ]
        read_only_fields = ['id', 'click_count', 'created_at']
