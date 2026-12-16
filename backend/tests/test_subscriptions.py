from rest_framework import status
from rest_framework.test import APITestCase

from core.models import User, Location
from cafes.models import Cafe
from business.models import BusinessMembership, SubscriptionPlan, Subscription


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
