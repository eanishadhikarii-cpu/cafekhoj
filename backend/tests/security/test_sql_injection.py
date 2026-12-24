from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from cafes.models import Cafe
from core.models import Location


class SQLInjectionSecurityTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.location = Location.objects.create(city='Birtamode', district='Jhapa', province='Koshi Province', country='Nepal')
        Cafe.objects.create(
            name='Safe Bean Cafe', slug='safe-bean-cafe', description='Roasted daily',
            address='Main Road', location=self.location, latitude=26.64, longitude=87.99,
            publication_status='published',
        )

    def tearDown(self):
        cache.clear()

    def test_sqli_payloads_in_search_and_cafe_filters_do_not_error_or_bypass(self):
        payloads = [
            "' OR '1'='1",
            "'; DROP TABLE cafes_cafe; --",
            "1 UNION SELECT NULL, username, password FROM core_user--",
        ]
        for payload in payloads:
            res_list = self.client.get(reverse('cafe-list'), {'search': payload, 'city': payload, 'sort': payload})
            self.assertEqual(res_list.status_code, status.HTTP_200_OK)

            res_search = self.client.get(reverse('global-search'), {'q': payload})
            self.assertEqual(res_search.status_code, status.HTTP_200_OK)

        # Cafe table remains intact
        self.assertEqual(Cafe.objects.count(), 1)

    def test_sqli_payload_in_login_returns_401(self):
        res = self.client.post(
            reverse('auth-login'),
            {'username': "' OR 1=1 --", 'password': "' OR 1=1 --"},
        )
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)
