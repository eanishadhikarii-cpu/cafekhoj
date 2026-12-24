from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient


class AnalyticsSecurityTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def tearDown(self):
        cache.clear()

    def test_invalid_event_type_rejected(self):
        res = self.client.post(
            reverse('analytics-track'),
            {'event_type': 'malicious_event', 'anonymous_session_id': 'sess_1'},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_oversized_metadata_rejected(self):
        res = self.client.post(
            reverse('analytics-track'),
            {
                'event_type': 'listing_view',
                'anonymous_session_id': 'sess_1',
                'metadata': {'blob': 'A' * 3000},
            },
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_invalid_session_id_characters_rejected(self):
        res = self.client.post(
            reverse('analytics-track'),
            {
                'event_type': 'listing_view',
                'anonymous_session_id': '<script>alert(1)</script>',
            },
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_valid_analytics_event_succeeds_and_rate_limit_applies(self):
        ok_res = self.client.post(
            reverse('analytics-track'),
            {
                'event_type': 'listing_view',
                'anonymous_session_id': 'sess_valid_123',
                'metadata': {'source': 'homepage'},
            },
            format='json',
            REMOTE_ADDR='198.51.100.88',
        )
        self.assertEqual(ok_res.status_code, status.HTTP_201_CREATED)

        # Exceed 60/min analytics throttle
        last_status = None
        for _ in range(62):
            r = self.client.post(
                reverse('analytics-track'),
                {'event_type': 'listing_view', 'anonymous_session_id': 'sess_valid_123'},
                format='json',
                REMOTE_ADDR='198.51.100.88',
            )
            last_status = r.status_code
        self.assertEqual(last_status, status.HTTP_429_TOO_MANY_REQUESTS)
