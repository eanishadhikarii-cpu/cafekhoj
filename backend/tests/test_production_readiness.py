from unittest.mock import patch
from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APITestCase
from rest_framework import status
from core.models import User, Location
from cafes.models import Cafe


class ProductionReadinessRegressionTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.location = Location.objects.create(
            country='Nepal',
            province='Koshi',
            district='Jhapa',
            city='Birtamode',
            neighbourhood='Muktichowk',
            latitude=26.6441,
            longitude=87.9896,
            is_active=True,
        )
        self.cafe = Cafe.objects.create(
            name='Jhapa Roasters',
            slug='jhapa-roasters',
            address='Muktichowk, Birtamode',
            location=self.location,
            latitude=26.6441,
            longitude=87.9896,
            publication_status='published',
            verification_status='verified',
        )
        self.user = User.objects.create_user(
            username='tester_one',
            email='tester@example.com',
            password='StrongPassword!2026',
            is_email_verified=True,
        )

    @override_settings(DEBUG=False)
    def test_health_check_does_not_leak_db_internals_in_production(self):
        with patch('django.db.connection.ensure_connection', side_effect=RuntimeError('FATAL: tenant postgres.secretref not found')):
            res = self.client.get('/api/v1/health/')
        self.assertEqual(res.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        data = res.json()
        self.assertEqual(data['status'], 'unhealthy')
        self.assertEqual(data['database'], 'unavailable')
        self.assertNotIn('secretref', str(data))
        self.assertNotIn('FATAL', str(data))

    def test_duplicate_email_registration_returns_400_not_500(self):
        res = self.client.post(
            '/api/v1/auth/register/',
            {
                'username': 'another_user',
                'email': 'TESTER@example.com',
                'password': 'StrongPassword!2026',
                'confirm_password': 'StrongPassword!2026',
                'terms_accepted': True,
            },
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', res.data)

    def test_profile_patch_cannot_change_email_username_or_role(self):
        self.client.force_authenticate(user=self.user)
        res = self.client.patch(
            '/api/v1/auth/me/',
            {
                'first_name': 'Updated',
                'email': 'hacked@example.com',
                'username': 'hacked_user',
                'role': 'admin',
            },
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, 'Updated')
        self.assertEqual(self.user.email, 'tester@example.com')
        self.assertEqual(self.user.username, 'tester_one')
        self.assertEqual(self.user.role, 'customer')

    def test_reviews_invalid_rating_filter_returns_200(self):
        res = self.client.get(f'/api/v1/cafes/{self.cafe.id}/reviews/?rating=invalid')
        self.assertEqual(res.status_code, status.HTTP_200_OK)

    def test_cafe_detail_supports_slug_and_numeric_id(self):
        res_slug = self.client.get(f'/api/v1/cafes/{self.cafe.slug}/')
        self.assertEqual(res_slug.status_code, status.HTTP_200_OK)
        self.assertEqual(res_slug.data['name'], 'Jhapa Roasters')

        res_id = self.client.get(f'/api/v1/cafes/{self.cafe.id}/')
        self.assertEqual(res_id.status_code, status.HTTP_200_OK)
        self.assertEqual(res_id.data['slug'], 'jhapa-roasters')

    def test_operator_login_accepts_device_fields_without_custom_headers(self):
        operator = User.objects.create_user(
            username='op_no_hdr',
            email='op_no_hdr@example.com',
            password='StrongPassword!2026',
            role='business',
            is_email_verified=True,
        )
        res = self.client.post(
            '/api/v1/auth/login/',
            {
                'username': operator.username,
                'password': 'StrongPassword!2026',
                'device_id': 'dev_body_123',
                'device_name': 'Chrome Desktop',
            },
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('access', res.data)

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['access']}")
        dev_res = self.client.get('/api/v1/auth/devices/?device_id=dev_body_123')
        self.assertEqual(dev_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(dev_res.data), 1)
        self.assertTrue(dev_res.data[0]['is_current_device'])
        self.assertEqual(dev_res.data[0]['device_name'], 'Chrome Desktop')

    def test_login_returns_503_json_on_database_error(self):
        from django.db import OperationalError

        with patch('core.views.authenticate', side_effect=OperationalError('connection refused')):
            res = self.client.post(
                '/api/v1/auth/login/',
                {'username': 'tester_one', 'password': 'StrongPassword!2026'},
                format='json',
            )
        self.assertEqual(res.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertIn('error', res.data)

    def test_login_handles_non_string_fields_gracefully(self):
        res = self.client.post(
            '/api/v1/auth/login/',
            {'username': None, 'password': 123},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', res.data)

    @override_settings(DEBUG=False)
    def test_cors_preflight_allows_vercel_origin_and_headers(self):
        res = self.client.options(
            '/api/v1/auth/login/',
            HTTP_ORIGIN='https://cafekhoj.vercel.app',
            HTTP_ACCESS_CONTROL_REQUEST_METHOD='POST',
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS='content-type,authorization,x-device-id,x-device-name',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.headers.get('Access-Control-Allow-Origin'), 'https://cafekhoj.vercel.app')
        allowed_headers = (res.headers.get('Access-Control-Allow-Headers') or '').lower()
        for header in ('content-type', 'authorization', 'x-device-id', 'x-device-name'):
            self.assertIn(header, allowed_headers)
