from unittest.mock import patch
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from business.models import BusinessMembership
from cafes.google_places import sync_cafe_google_places
from cafes.models import Cafe, CafeChangeRequest
from core.models import Location, PlatformAdministrator, User
from reviews.models import Review, ReviewReport


class ThirdRoundPenetrationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.location = Location.objects.create(
            city='Birtamode', district='Jhapa', province='Koshi Province', country='Nepal'
        )
        self.reviewer = User.objects.create_user(
            username='r3_reviewer',
            email='private_reviewer@cafekhoj.np',
            password='Password123!',
            phone='+977-9800001234',
            role='customer',
            is_email_verified=True,
        )
        self.owner = User.objects.create_user(
            username='r3_owner',
            email='r3owner@cafekhoj.np',
            password='Password123!',
            role='operator',
            is_email_verified=True,
        )
        self.admin = User.objects.create_superuser(
            username='r3_admin',
            email='r3admin@cafekhoj.np',
            password='AdminPassword123!',
            role='admin',
            is_email_verified=True,
        )
        PlatformAdministrator.objects.create(user=self.admin, is_primary=True)

        self.cafe = Cafe.objects.create(
            name='R3 Bean House',
            slug='r3-bean-house',
            description='Desc',
            address='Birtamode',
            location=self.location,
            latitude=26.64,
            longitude=87.99,
            publication_status='published',
        )
        BusinessMembership.objects.create(user=self.owner, cafe=self.cafe, role='owner')

    def test_public_reviews_do_not_expose_reviewer_email_or_phone(self):
        Review.objects.create(
            cafe=self.cafe,
            user=self.reviewer,
            rating=5,
            review_text='Clean espresso',
            moderation_status='published',
        )
        res = self.client.get(reverse('cafe-reviews', kwargs={'cafe_id': self.cafe.id}))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        items = res.data['results'] if isinstance(res.data, dict) and 'results' in res.data else res.data
        self.assertEqual(len(items), 1)
        user_obj = items[0]['user']
        self.assertEqual(user_obj['username'], 'r3_reviewer')
        self.assertNotIn('email', user_obj)
        self.assertNotIn('phone', user_obj)
        self.assertNotIn('role', user_obj)

    def test_profile_avatar_and_change_request_reject_unsafe_url_schemes(self):
        self.client.force_authenticate(user=self.reviewer)
        avatar_res = self.client.patch(
            reverse('auth-me'),
            {'avatar_url': 'http://127.0.0.1/internal.png'},
        )
        self.assertEqual(avatar_res.status_code, status.HTTP_400_BAD_REQUEST)

        change_req = CafeChangeRequest.objects.create(
            cafe=self.cafe,
            requested_by=self.owner,
            proposed_changes={'website': 'javascript:alert(1)'},
        )
        self.client.force_authenticate(user=self.admin)
        review_res = self.client.post(
            reverse('cafe-change-request-review', kwargs={'pk': change_req.id}),
            {'decision': 'approve'},
            format='json',
        )
        self.assertEqual(review_res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_google_places_error_does_not_leak_api_key_in_message(self):
        with self.settings(GOOGLE_PLACES_API_KEY='SECRET_GOOGLE_KEY_XYZ'):
            with patch('urllib.request.urlopen', side_effect=RuntimeError('HTTP Error for key=SECRET_GOOGLE_KEY_XYZ')):
                result = sync_cafe_google_places(self.cafe)
                self.assertEqual(result['status'], 'error')
                self.assertNotIn('SECRET_GOOGLE_KEY_XYZ', result['message'])

    def test_nearby_rejects_nan_and_excessive_radius(self):
        res_nan = self.client.get(reverse('cafe-nearby'), {'lat': 'nan', 'lng': '87.99'})
        self.assertEqual(res_nan.status_code, status.HTTP_400_BAD_REQUEST)

        res_big = self.client.get(reverse('cafe-nearby'), {'lat': '26.64', 'lng': '87.99', 'radius': '50000'})
        self.assertEqual(res_big.status_code, status.HTTP_400_BAD_REQUEST)

    def test_admin_report_resolve_validates_status_choices(self):
        rev = Review.objects.create(
            cafe=self.cafe, user=self.reviewer, rating=4, review_text='Nice', moderation_status='published'
        )
        report = ReviewReport.objects.create(review=rev, reporter=self.owner, reason='spam')
        self.client.force_authenticate(user=self.admin)
        res = self.client.post(
            reverse('admin-api-report-resolve', kwargs={'pk': report.id}),
            {'status': 'arbitrary_unvalidated_status'},
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_csv_import_rejects_oversized_payload(self):
        self.client.force_authenticate(user=self.admin)
        oversized = 'name,address,city,latitude,longitude\n' + ('A,B,C,26.6,87.9\n' * 150000)
        res = self.client.post(reverse('admin-api-import'), {'csv_text': oversized}, format='json')
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
