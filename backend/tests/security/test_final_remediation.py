from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from business.models import SubscriptionPlan, SubscriptionRequest
from cafes.models import Cafe
from core.models import Location, PlatformAdministrator, User


class FinalRemediationSecurityTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.location = Location.objects.create(
            city='Birtamode', district='Jhapa', province='Koshi Province', country='Nepal'
        )
        self.user = User.objects.create_user(
            username='open_fix_user',
            email='openfix@cafekhoj.np',
            password='StrongPassword123!',
            role='customer',
            is_email_verified=True,
        )
        self.admin = User.objects.create_superuser(
            username='open_fix_admin',
            email='openfixadmin@cafekhoj.np',
            password='AdminPassword123!',
            role='admin',
            is_email_verified=True,
        )
        PlatformAdministrator.objects.create(user=self.admin, is_primary=True)

        self.cafe = Cafe.objects.create(
            name='OpenFix Cafe',
            slug='openfix-cafe',
            description='Desc',
            address='Birtamode',
            location=self.location,
            latitude=26.64,
            longitude=87.99,
            publication_status='published',
        )
        self.plan = SubscriptionPlan.objects.create(
            name='Featured Showcase', code='featured', price=500, duration_days=30, is_active=True
        )

    def tearDown(self):
        cache.clear()

    def test_suspended_user_rejected_on_existing_access_and_refresh_tokens(self):
        login_res = self.client.post(
            reverse('auth-login'),
            {'username': 'openfix@cafekhoj.np', 'password': 'StrongPassword123!'},
        )
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)
        access = login_res.data['access']
        refresh = login_res.data['refresh']

        # Suspend account after tokens were issued
        self.user.is_suspended = True
        self.user.save(update_fields=['is_suspended'])

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')
        me_res = self.client.get(reverse('auth-me'))
        self.assertEqual(me_res.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.credentials()
        refresh_res = self.client.post(reverse('token-refresh'), {'refresh': refresh})
        self.assertEqual(refresh_res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_refresh_endpoint_rate_limited_while_normal_rotation_works(self):
        login_res = self.client.post(
            reverse('auth-login'),
            {'username': 'openfix@cafekhoj.np', 'password': 'StrongPassword123!'},
            REMOTE_ADDR='198.51.100.90',
        )
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)
        refresh = login_res.data['refresh']

        # Legitimate rotation works
        ok_refresh = self.client.post(
            reverse('token-refresh'),
            {'refresh': refresh},
            REMOTE_ADDR='198.51.100.90',
        )
        self.assertEqual(ok_refresh.status_code, status.HTTP_200_OK)
        self.assertIn('access', ok_refresh.data)

        # Exceeding 30/min refresh throttle returns 429
        last_status = None
        for _ in range(31):
            r = self.client.post(
                reverse('token-refresh'),
                {'refresh': 'invalid-token'},
                REMOTE_ADDR='198.51.100.90',
            )
            last_status = r.status_code
        self.assertEqual(last_status, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_admin_subscription_duration_validation_rejects_invalid_values(self):
        self.client.force_authenticate(user=self.admin)

        for bad_days in (0, -5, 4000, 'abc'):
            res_assign = self.client.post(
                reverse('admin-sub-assign'),
                {'cafe_id': self.cafe.id, 'plan_id': self.plan.id, 'duration_days': bad_days},
                format='json',
            )
            self.assertEqual(res_assign.status_code, status.HTTP_400_BAD_REQUEST)

        sub_req = SubscriptionRequest.objects.create(
            request_reference='REQ-DUR-TEST-1',
            cafe=self.cafe,
            requested_by=self.user,
            plan=self.plan,
            request_type='new',
            amount_npr=500,
            duration_days=30,
            status='PENDING',
        )
        res_review_bad = self.client.post(
            reverse('admin-sub-request-review', kwargs={'pk': sub_req.id}),
            {'decision': 'approve', 'duration_days': 0},
            format='json',
        )
        self.assertEqual(res_review_bad.status_code, status.HTTP_400_BAD_REQUEST)

        res_review_ok = self.client.post(
            reverse('admin-sub-request-review', kwargs={'pk': sub_req.id}),
            {'decision': 'approve', 'duration_days': 30},
            format='json',
        )
        self.assertEqual(res_review_ok.status_code, status.HTTP_200_OK)
