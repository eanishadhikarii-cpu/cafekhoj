from datetime import timedelta
from unittest.mock import patch

from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from core.models import User, Location
from cafes.models import Cafe
from business.models import (
    BusinessMembership, Notification, Subscription,
    SubscriptionHistory, SubscriptionPlan, SubscriptionRequest,
)
from business.entitlements import (
    assign_and_activate_subscription,
    create_notification,
    get_cafe_entitlements,
    process_subscriptions_lifecycle,
    retry_pending_notification_emails,
)


class SubscriptionLifecycleTests(APITestCase):
    def setUp(self):
        self.location = Location.objects.create(
            city='Birtamode', neighbourhood='Muktichowk', district='Jhapa'
        )
        self.admin = User.objects.create_user(
            username='sub_admin', email='sub_admin@cafekhoj.np', password='AdminPass123!',
            role='admin', is_staff=True, is_superuser=True, is_email_verified=True
        )
        self.owner = User.objects.create_user(
            username='sub_owner', email='sub_owner@cafekhoj.np', password='OwnerPass123!',
            role='operator', is_email_verified=True
        )
        self.cafe = Cafe.objects.create(
            name='Subscription Test Cafe',
            description='Specialty coffee',
            address='Muktichowk, Birtamode',
            location=self.location,
            latitude=26.6343,
            longitude=87.9863,
            publication_status='published',
            verification_status='verified',
        )
        BusinessMembership.objects.create(cafe=self.cafe, user=self.owner, role='owner')

        self.free_plan = SubscriptionPlan.objects.create(
            name='Free Explorer', code='free', price=0, billing_period='monthly',
            features=['Verified public listing.'], is_active=True, display_order=1
        )
        self.featured_plan = SubscriptionPlan.objects.create(
            name='Featured Showcase', code='featured', price=500, billing_period='monthly',
            features=['Featured showcase badge.'], is_active=True, display_order=2
        )
        self.premium_plan = SubscriptionPlan.objects.create(
            name='Premium Business', code='premium', price=1000, billing_period='monthly',
            features=['Digital menu and prices editor.'], is_active=True, display_order=3
        )

    def test_public_can_list_subscription_plans(self):
        res = self.client.get('/api/v1/subscription-plans/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res.data), 3)

    def test_unauthenticated_subscription_inquiry_rejected(self):
        res = self.client.post(
            '/api/v1/subscriptions/inquire/',
            {'cafe_id': self.cafe.id, 'plan_id': self.free_plan.id},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_free_plan_activates_immediately_and_paid_plan_requires_verification(self):
        self.client.force_authenticate(user=self.owner)

        # 1. Activate Free Explorer
        free_res = self.client.post(
            '/api/v1/subscriptions/inquire/',
            {'cafe_id': self.cafe.id, 'plan_id': self.free_plan.id},
            format='json',
        )
        self.assertEqual(free_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(free_res.data['status'], 'active')
        self.assertTrue(free_res.data['subscription']['is_active'])

        # 2. Request Premium Business (paid) -> pending_payment, not simulated active
        paid_res = self.client.post(
            '/api/v1/subscriptions/inquire/',
            {'cafe_id': self.cafe.id, 'plan_id': self.premium_plan.id, 'payment_method_intent': 'Fonepay Direct QR'},
            format='json',
        )
        self.assertEqual(paid_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(paid_res.data['status'], 'pending_payment')
        self.assertFalse(paid_res.data['subscription']['is_active'])
        paid_sub_id = paid_res.data['subscription']['id']

        # 3. Check subscription status endpoint
        status_res = self.client.get(f'/api/v1/subscriptions/status/?cafe_id={self.cafe.id}')
        self.assertEqual(status_res.status_code, status.HTTP_200_OK)
        self.assertEqual(status_res.data['active_subscription']['plan']['code'], 'free')
        self.assertEqual(status_res.data['pending_subscription']['plan']['code'], 'premium')

        # 4. Admin verifies paid subscription -> upgrades to premium, deactivates free
        self.client.force_authenticate(user=self.admin)
        verify_res = self.client.post(
            f'/api/v1/admin-api/subscriptions/{paid_sub_id}/verify/',
            {'decision': 'approve'},
            format='json',
        )
        self.assertEqual(verify_res.status_code, status.HTTP_200_OK)
        self.assertEqual(verify_res.data['status'], 'active')
        self.assertTrue(verify_res.data['is_active'])
        self.assertEqual(Subscription.objects.filter(cafe=self.cafe, is_active=True).count(), 1)

        # 5. Downgrade back to Free Explorer immediately
        self.client.force_authenticate(user=self.owner)
        downgrade_res = self.client.post(
            '/api/v1/subscriptions/inquire/',
            {'cafe_id': self.cafe.id, 'plan_id': self.free_plan.id},
            format='json',
        )
        self.assertEqual(downgrade_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(downgrade_res.data['status'], 'active')
        self.assertEqual(Subscription.objects.filter(cafe=self.cafe, is_active=True).count(), 1)
        self.assertEqual(Subscription.objects.get(cafe=self.cafe, is_active=True).plan.code, 'free')

    def test_owner_paid_request_is_pending_and_cannot_choose_duration(self):
        self.client.force_authenticate(user=self.owner)
        res = self.client.post('/api/v1/subscriptions/request/', {
            'cafe_id': self.cafe.id,
            'plan_id': self.premium_plan.id,
            'request_type': 'new',
            'duration_days': 9999,
            'payment_reference': 'PAY-101',
        }, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data['status'], 'PENDING')
        self.assertEqual(res.data['duration_days'], self.premium_plan.duration_days)
        self.assertFalse(Subscription.objects.filter(cafe=self.cafe, is_active=True).exists())
        duplicate = self.client.post('/api/v1/subscriptions/request/', {
            'cafe_id': self.cafe.id, 'plan_id': self.premium_plan.id, 'request_type': 'new'
        }, format='json')
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)

    def test_admin_assignment_snapshots_privileges_and_terms(self):
        self.client.force_authenticate(user=self.owner)
        forbidden = self.client.post('/api/v1/admin-api/subscriptions/assign/', {
            'cafe_code': self.cafe.cafe_code, 'plan_id': self.premium_plan.id
        }, format='json')
        self.assertEqual(forbidden.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.admin)
        with patch('business.entitlements._send_notification_email', return_value=True):
            res = self.client.post('/api/v1/admin-api/subscriptions/assign/', {
                'cafe_code': self.cafe.cafe_code,
                'plan_id': self.premium_plan.id,
                'duration_days': 45,
                'payment_reference': 'BANK-778',
                'privilege_overrides': {'review_reply': False, 'advanced_analytics': True},
            }, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        subscription = Subscription.objects.get(pk=res.data['subscription']['id'])
        self.assertEqual(subscription.duration_days, 45)
        self.assertEqual(subscription.terms_snapshot['price_npr'], '1000.00')
        self.assertFalse(get_cafe_entitlements(self.cafe.id)['privileges']['review_reply'])
        self.assertTrue(get_cafe_entitlements(self.cafe.id)['privileges']['advanced_analytics'])
        self.assertTrue(SubscriptionHistory.objects.filter(subscription=subscription, action='assigned').exists())

    def test_expiry_restores_free_and_is_idempotent(self):
        now = timezone.now()
        with patch('business.entitlements._send_notification_email', return_value=True):
            sub = assign_and_activate_subscription(
                cafe=self.cafe, plan=self.premium_plan, admin_user=self.admin,
                started_at=now - timedelta(days=31), duration_days=30,
            )
            first = process_subscriptions_lifecycle(now=now)
            second = process_subscriptions_lifecycle(now=now)
        sub.refresh_from_db()
        self.assertEqual(sub.status, 'expired')
        self.assertFalse(sub.is_active)
        self.assertEqual(get_cafe_entitlements(self.cafe.id)['plan_code'], 'free')
        self.assertEqual(first['expired_count'], 1)
        self.assertEqual(second['expired_count'], 0)
        self.assertTrue(SubscriptionHistory.objects.filter(subscription=sub, action='expired').exists())

    def test_rejected_cancellation_restores_period_access_state(self):
        now = timezone.now()
        with patch('business.entitlements._send_notification_email', return_value=True):
            sub = assign_and_activate_subscription(
                cafe=self.cafe, plan=self.premium_plan, admin_user=self.admin,
                started_at=now, duration_days=30,
            )
        self.client.force_authenticate(user=self.owner)
        cancel = self.client.post('/api/v1/subscriptions/cancel-request/', {
            'cafe_id': self.cafe.id, 'reason': 'Closing for renovations'
        }, format='json')
        self.assertEqual(cancel.status_code, status.HTTP_200_OK)
        sub.refresh_from_db()
        self.assertTrue(sub.cancel_at_period_end)
        request_id = cancel.data['request']['id']

        self.client.force_authenticate(user=self.admin)
        rejected = self.client.post(f'/api/v1/admin-api/subscriptions/requests/{request_id}/review/', {
            'decision': 'reject', 'rejection_reason': 'Please confirm business details'
        }, format='json')
        self.assertEqual(rejected.status_code, status.HTTP_200_OK)
        sub.refresh_from_db()
        self.assertFalse(sub.cancel_at_period_end)
        self.assertEqual(sub.status, 'active')

    def test_failed_notification_email_is_retried_once_and_tracked(self):
        with patch('business.entitlements._send_notification_email', return_value=False):
            notification = create_notification(
                recipient=self.owner,
                cafe=self.cafe,
                notification_type='subscription_expiring',
                title='Expiry reminder',
                message='Renew your subscription.',
                send_email=True,
            )
        notification.refresh_from_db()
        self.assertEqual(notification.email_attempts, 1)
        self.assertFalse(notification.email_sent)

        notification.email_last_attempt_at = timezone.now() - timedelta(hours=2)
        notification.save(update_fields=['email_last_attempt_at'])
        with patch('business.entitlements._send_notification_email', return_value=True) as send_mail:
            self.assertEqual(retry_pending_notification_emails(), 1)
        notification.refresh_from_db()
        self.assertEqual(send_mail.call_count, 1)
        self.assertTrue(notification.email_sent)
        self.assertEqual(notification.email_attempts, 2)

    def test_admin_subscription_action_validates_duration_and_override_keys(self):
        self.client.force_authenticate(user=self.admin)
        sub = assign_and_activate_subscription(
            cafe=self.cafe, plan=self.featured_plan, admin_user=self.admin, duration_days=30
        )

        for action in ('extend', 'renew'):
            res = self.client.post(
                f'/api/v1/admin-api/subscriptions/{sub.id}/action/',
                {'action': action, 'duration_days': -5},
                format='json',
            )
            self.assertEqual(res.status_code, 400)

        sub.status = 'suspended'
        sub.is_active = False
        sub.ends_at = timezone.now() - timedelta(days=1)
        sub.save(update_fields=['status', 'is_active', 'ends_at'])
        res_reactivate = self.client.post(
            f'/api/v1/admin-api/subscriptions/{sub.id}/action/',
            {'action': 'reactivate', 'duration_days': -5},
            format='json',
        )
        self.assertEqual(res_reactivate.status_code, 400)

        res_upgrade = self.client.post(
            f'/api/v1/admin-api/subscriptions/{sub.id}/action/',
            {'action': 'upgrade', 'plan_id': self.premium_plan.id, 'duration_days': 99999},
            format='json',
        )
        self.assertEqual(res_upgrade.status_code, 400)

        res_override = self.client.post(
            f'/api/v1/admin-api/subscriptions/{sub.id}/action/',
            {
                'action': 'customize_privileges',
                'privilege_overrides': {'menu_editor': True, 'malicious_key': True},
            },
            format='json',
        )
        self.assertEqual(res_override.status_code, 200)
        sub.refresh_from_db()
        self.assertEqual(sub.privilege_overrides, {'menu_editor': True})

    def test_email_helpers_escape_html_names(self):
        from django.core import mail
        from core.email import send_otp_verification_email, send_password_reset_email

        mail.outbox.clear()
        self.assertTrue(
            send_otp_verification_email(
                email='escape@test.np', otp_code='123456', first_name='<script>alert(1)</script>'
            )
        )
        self.assertTrue(
            send_password_reset_email(
                recipient_email='escape@test.np', otp_code='654321', recipient_name='<b>Owner</b>'
            )
        )
        self.assertEqual(len(mail.outbox), 2)
        otp_html = mail.outbox[0].alternatives[0][0]
        reset_html = mail.outbox[1].alternatives[0][0]
        self.assertNotIn('<script>alert(1)</script>', otp_html)
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;', otp_html)
        self.assertNotIn('<b>Owner</b>', reset_html)
        self.assertIn('&lt;b&gt;Owner&lt;/b&gt;', reset_html)
