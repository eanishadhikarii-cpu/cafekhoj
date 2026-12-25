import ipaddress
from unittest.mock import patch
from django.core.cache import cache
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from business.models import BusinessMembership, SubscriptionPayment, SubscriptionPlan
from cafes.models import Cafe
from core.models import Location, PlatformAdministrator, User
from core.throttling import CafeKhojScopedRateThrottle, get_client_ip
from reviews.models import Review


class SecondRoundPenetrationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.csrf_client = APIClient(enforce_csrf_checks=True)
        self.location = Location.objects.create(
            city='Birtamode', district='Jhapa', province='Koshi Province', country='Nepal'
        )
        self.customer = User.objects.create_user(
            username='p2_cust', email='p2cust@cafekhoj.np', password='Password123!', role='customer', is_email_verified=True
        )
        self.owner = User.objects.create_user(
            username='p2_owner', email='p2owner@cafekhoj.np', password='Password123!', role='operator', is_email_verified=True
        )
        self.staff = User.objects.create_user(
            username='p2_staff', email='p2staff@cafekhoj.np', password='Password123!', role='operator', is_email_verified=True
        )
        self.admin = User.objects.create_superuser(
            username='p2_admin', email='p2admin@cafekhoj.np', password='AdminPassword123!', role='admin', is_email_verified=True
        )
        PlatformAdministrator.objects.create(user=self.admin, is_primary=True)

        self.cafe = Cafe.objects.create(
            name='P2 Roasters', slug='p2-roasters', description='Desc', address='Birtamode',
            location=self.location, latitude=26.64, longitude=87.99, publication_status='published'
        )
        BusinessMembership.objects.create(user=self.owner, cafe=self.cafe, role='owner')
        BusinessMembership.objects.create(user=self.staff, cafe=self.cafe, role='staff')

        self.paid_plan = SubscriptionPlan.objects.create(
            name='Featured Showcase', code='featured', price=500, duration_days=30, is_active=True
        )

    def tearDown(self):
        cache.clear()

    @override_settings(
        DEBUG=False,
        CORS_ALLOW_ALL_ORIGINS=False,
        CORS_ALLOWED_ORIGINS=['https://cafekhoj.vercel.app'],
    )
    def test_cors_rejects_arbitrary_vercel_origin_and_allows_official_origin(self):
        evil_res = self.client.options(
            reverse('auth-login'),
            HTTP_ORIGIN='https://evil-attacker.vercel.app',
            HTTP_ACCESS_CONTROL_REQUEST_METHOD='POST',
        )
        self.assertNotIn('Access-Control-Allow-Origin', evil_res)

        ok_res = self.client.options(
            reverse('auth-login'),
            HTTP_ORIGIN='https://cafekhoj.vercel.app',
            HTTP_ACCESS_CONTROL_REQUEST_METHOD='POST',
        )
        self.assertEqual(ok_res.get('Access-Control-Allow-Origin'), 'https://cafekhoj.vercel.app')
        self.assertEqual(ok_res.get('Access-Control-Allow-Credentials'), 'true')

    def test_cookie_auth_enforces_csrf_on_unsafe_requests_and_sets_no_store(self):
        login_res = self.csrf_client.post(
            reverse('auth-login'),
            {'username': 'p2cust@cafekhoj.np', 'password': 'Password123!'},
        )
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)
        self.assertEqual(login_res.get('Cache-Control'), 'no-store')

        # Cookie-authenticated POST without X-CSRFToken must be rejected with 403
        no_csrf = self.csrf_client.post(reverse('favourite-toggle'), {'cafe_id': self.cafe.id})
        self.assertEqual(no_csrf.status_code, status.HTTP_403_FORBIDDEN)

        # With valid CSRF token from cookie, POST succeeds
        csrf_token = self.csrf_client.cookies['csrftoken'].value
        with_csrf = self.csrf_client.post(
            reverse('favourite-toggle'),
            {'cafe_id': self.cafe.id},
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(with_csrf.status_code, status.HTTP_200_OK)

    def test_redis_cache_outage_fails_closed_for_login_throttle(self):
        with patch('core.throttling.cache.get', side_effect=ConnectionError('Redis down')), \
             patch('core.throttling.cache.set', side_effect=ConnectionError('Redis down')):
            res = self.client.post(
                reverse('auth-login'),
                {'username': 'p2cust@cafekhoj.np', 'password': 'Password123!'},
            )
            self.assertEqual(res.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_client_ip_ignores_spoofed_x_forwarded_for(self):
        request = RequestFactory().get(
            '/',
            HTTP_X_FORWARDED_FOR='198.51.100.200, 198.51.100.201',
            HTTP_CF_CONNECTING_IP='203.0.113.42',
        )
        request.META['REMOTE_ADDR'] = '10.0.0.12'

        # Header presence alone must not establish proxy trust.
        with override_settings(TRUSTED_PROXY_CIDRS=[]):
            self.assertEqual(get_client_ip(request), '10.0.0.12')
            self.assertEqual(CafeKhojScopedRateThrottle().get_ident(request), '10.0.0.12')

        with override_settings(TRUSTED_PROXY_CIDRS=[ipaddress.ip_network('10.0.0.0/8')]):
            self.assertEqual(get_client_ip(request), '203.0.113.42')
            self.assertEqual(CafeKhojScopedRateThrottle().get_ident(request), '203.0.113.42')

        request.META['REMOTE_ADDR'] = '198.51.100.20'
        self.assertEqual(get_client_ip(request), '198.51.100.20')

        request.META['REMOTE_ADDR'] = '10.0.0.12'
        request.META['HTTP_CF_CONNECTING_IP'] = 'not-an-ip'
        with override_settings(TRUSTED_PROXY_CIDRS=[ipaddress.ip_network('10.0.0.0/8')]):
            self.assertEqual(get_client_ip(request), '10.0.0.12')

        request.META['HTTP_CF_CONNECTING_IP'] = '203.0.113.42, 203.0.113.43'
        with override_settings(TRUSTED_PROXY_CIDRS=[ipaddress.ip_network('10.0.0.0/8')]):
            self.assertEqual(get_client_ip(request), '10.0.0.12')

        request.META['REMOTE_ADDR'] = '2001:db8:1::12'
        request.META['HTTP_CF_CONNECTING_IP'] = '2001:db8:2::42'
        with override_settings(TRUSTED_PROXY_CIDRS=[ipaddress.ip_network('2001:db8:1::/48')]):
            self.assertEqual(get_client_ip(request), '2001:db8:2::42')

        request.META['REMOTE_ADDR'] = '2001:db8:2::12'
        with override_settings(TRUSTED_PROXY_CIDRS=[ipaddress.ip_network('2001:db8:1::/48')]):
            self.assertEqual(get_client_ip(request), '2001:db8:2::12')

    def test_cafe_photo_and_website_reject_javascript_urls(self):
        self.client.force_authenticate(user=self.owner)
        photo_res = self.client.post(
            reverse('cafe-photo-list-create', kwargs={'cafe_id': self.cafe.id}),
            {'image_url': 'javascript:alert(1)'},
        )
        self.assertEqual(photo_res.status_code, status.HTTP_400_BAD_REQUEST)

        cafe_res = self.client.patch(
            reverse('cafe-update', kwargs={'pk': self.cafe.id}),
            {'website': 'javascript:alert(1)'},
        )
        self.assertEqual(cafe_res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_staff_cannot_submit_subscription_or_cancellation_and_payment_ref_cannot_replay(self):
        self.client.force_authenticate(user=self.staff)
        staff_req = self.client.post(
            reverse('subscriptions-request'),
            {'cafe_id': self.cafe.id, 'plan_id': self.paid_plan.id, 'request_type': 'new'},
        )
        self.assertEqual(staff_req.status_code, status.HTTP_403_FORBIDDEN)

        # Verified payment reference cannot be reused by owner
        SubscriptionPayment.objects.create(
            cafe=self.cafe, amount_npr=500, payment_reference='TXN-VERIFIED-999', verification_status='VERIFIED'
        )
        self.client.force_authenticate(user=self.owner)
        replay_req = self.client.post(
            reverse('subscriptions-request'),
            {
                'cafe_id': self.cafe.id,
                'plan_id': self.paid_plan.id,
                'request_type': 'new',
                'payment_reference': 'TXN-VERIFIED-999',
            },
        )
        self.assertEqual(replay_req.status_code, status.HTTP_400_BAD_REQUEST)

    def test_review_helpful_deduplicates_per_user(self):
        review = Review.objects.create(
            cafe=self.cafe, user=self.customer, rating=5, review_text='Great espresso', moderation_status='published'
        )
        self.client.force_authenticate(user=self.owner)
        r1 = self.client.post(reverse('review-helpful', kwargs={'pk': review.id}))
        self.assertEqual(r1.status_code, status.HTTP_200_OK)
        self.assertEqual(r1.data['helpful_count'], 1)

        r2 = self.client.post(reverse('review-helpful', kwargs={'pk': review.id}))
        self.assertEqual(r2.status_code, status.HTTP_200_OK)
        self.assertEqual(r2.data['helpful_count'], 1)
        self.assertTrue(r2.data['already_marked'])

    def test_permission_matrix_across_roles(self):
        # Anonymous: public cafes allowed (200), business/admin blocked (401/403)
        self.client.force_authenticate(user=None)
        self.assertEqual(self.client.get(reverse('cafe-list')).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get(reverse('business-dashboard')).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.get(reverse('admin-api-dashboard')).status_code, status.HTTP_401_UNAUTHORIZED)

        # Customer: admin & unmanaged cafe update blocked (403)
        self.client.force_authenticate(user=self.customer)
        self.assertEqual(self.client.get(reverse('admin-api-dashboard')).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.patch(reverse('cafe-update', kwargs={'pk': self.cafe.id}), {'name': 'Hack'}).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Admin: admin dashboard allowed (200)
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(self.client.get(reverse('admin-api-dashboard')).status_code, status.HTTP_200_OK)
