from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from cafes.models import Cafe
from core.models import Location, User


class XSSSecurityTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.location = Location.objects.create(city='Birtamode', district='Jhapa', province='Koshi Province', country='Nepal')
        self.user = User.objects.create_user(
            username='xss_user', email='xss@cafekhoj.np', password='Password123!', role='customer', is_email_verified=True
        )
        self.cafe = Cafe.objects.create(
            name='XSS Test Cafe', slug='xss-test-cafe', description='Normal desc',
            address='Birtamode', location=self.location, latitude=26.64, longitude=87.99,
            publication_status='published',
        )

    def test_xss_marker_in_review_is_returned_as_json_with_security_headers(self):
        self.client.force_authenticate(user=self.user)
        marker = '<script>window.__xss_marker=true;</script>'
        res = self.client.post(
            reverse('cafe-reviews', kwargs={'cafe_id': self.cafe.id}),
            {'rating': 5, 'review_text': f'Great coffee {marker}'},
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res['Content-Type'], 'application/json')
        self.assertIn('Content-Security-Policy', res)
        self.assertEqual(res['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(res['X-Frame-Options'], 'DENY')
