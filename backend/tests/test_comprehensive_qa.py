import re
from concurrent.futures import ThreadPoolExecutor

import pytest
from django.db import IntegrityError, connection, transaction
from django.test import TransactionTestCase, override_settings
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from business.models import BusinessMembership, Notification, Subscription, SubscriptionPayment, SubscriptionPlan
from cafes.models import Cafe, CafeFacility, CafeIdSequence
from core.models import Location, User
from reviews.models import Review
from tests.factories import (
    BusinessMembershipFactory,
    CafeFactory,
    CategoryFactory,
    FacilityFactory,
    LocationFactory,
    MenuItemFactory,
    NotificationFactory,
    ReviewFactory,
    SubscriptionFactory,
    SubscriptionPaymentFactory,
    SubscriptionPlanFactory,
    UserFactory,
)


@override_settings(TURNSTILE_ENABLED=False)
class ModelConstraintAndSequenceTests(TransactionTestCase):
    def test_cafe_code_format_sequential_immutable_and_never_reused(self):
        loc = LocationFactory()
        owner = UserFactory(role='operator')
        c1 = CafeFactory(submitted_by=owner, location=loc, name='First Cafe')
        c2 = CafeFactory(submitted_by=owner, location=loc, name='Second Cafe')

        self.assertRegex(c1.cafe_code, r'^CK-\d{6}$')
        self.assertRegex(c2.cafe_code, r'^CK-\d{6}$')
        self.assertNotEqual(c1.cafe_code, c2.cafe_code)

        # Immutable on save
        original_code = c1.cafe_code
        c1.cafe_code = 'CK-999999'
        c1.save()
        c1.refresh_from_db()
        self.assertEqual(c1.cafe_code, original_code)

        # Deleted cafe ID is never reused
        deleted_code = c2.cafe_code
        c2.delete()
        c3 = CafeFactory(submitted_by=owner, location=loc, name='Third Cafe')
        self.assertNotEqual(c3.cafe_code, deleted_code)

    def test_concurrent_cafe_id_sequence_is_unique(self):
        if connection.vendor == 'sqlite':
            self.skipTest('SQLite does not support concurrent select_for_update across threads; verified on PostgreSQL.')

        def _next(_):
            return CafeIdSequence.next_cafe_code()

        with ThreadPoolExecutor(max_workers=4) as pool:
            codes = list(pool.map(_next, range(12)))

        self.assertEqual(len(codes), len(set(codes)))
        for code in codes:
            self.assertRegex(code, r'^CK-\d{6}$')

    def test_location_unique_city_neighbourhood_constraint(self):
        Location.objects.create(city='Damak', neighbourhood='Chowk')
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Location.objects.create(city='Damak', neighbourhood='Chowk')


@override_settings(TURNSTILE_ENABLED=False)
class DiscoverySearchAndQueryPerformanceTests(APITestCase):
    def setUp(self):
        self.client = APIClient()
        self.loc_birtamode = LocationFactory(city='Birtamode', neighbourhood='Mukti Chowk')
        self.loc_damak = LocationFactory(city='Damak', neighbourhood='Belbari Road')
        self.cat_specialty = CategoryFactory(name='Specialty Coffee')
        self.fac_wifi = FacilityFactory(name='High-Speed Wi-Fi')

        self.cafe_a = CafeFactory(
            name='Himalayan Roast',
            location=self.loc_birtamode,
            publication_status='published',
            verification_status='verified',
        )
        self.cafe_a.categories.add(self.cat_specialty)
        CafeFacility.objects.create(cafe=self.cafe_a, facility=self.fac_wifi)

        self.cafe_b = CafeFactory(
            name='Damak Study Hub',
            location=self.loc_damak,
            publication_status='published',
        )
        self.cafe_pending = CafeFactory(
            name='Hidden Pending Cafe',
            location=self.loc_birtamode,
            publication_status='pending_review',
        )

    def test_public_listing_excludes_pending_and_supports_filters(self):
        res = self.client.get('/api/v1/cafes/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        names = [c['name'] for c in res.data['results']]
        self.assertIn('Himalayan Roast', names)
        self.assertIn('Damak Study Hub', names)
        self.assertNotIn('Hidden Pending Cafe', names)

        # Search by name
        res_search = self.client.get('/api/v1/cafes/?search=Himalayan')
        self.assertEqual(len(res_search.data['results']), 1)
        self.assertEqual(res_search.data['results'][0]['name'], 'Himalayan Roast')

        # Filter by city
        res_city = self.client.get('/api/v1/cafes/?city=Damak')
        self.assertEqual(len(res_city.data['results']), 1)
        self.assertEqual(res_city.data['results'][0]['name'], 'Damak Study Hub')

        # Empty search returns empty paginated result cleanly
        res_empty = self.client.get('/api/v1/cafes/?search=NoSuchCafeXYZ')
        self.assertEqual(res_empty.status_code, status.HTTP_200_OK)
        self.assertEqual(res_empty.data['results'], [])

    def test_cafe_listing_query_count_reasonable(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        for i in range(8):
            CafeFactory(name=f'Batch Cafe {i}', location=self.loc_birtamode, publication_status='published')

        with CaptureQueriesContext(connection) as ctx:
            res = self.client.get('/api/v1/cafes/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertLessEqual(len(ctx), 20, msg=f'Unexpectedly high query count: {len(ctx)}')


@override_settings(TURNSTILE_ENABLED=False)
class ReviewLifecycleAndModerationTests(APITestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = UserFactory(role='operator')
        self.customer = UserFactory(role='customer')
        self.other_customer = UserFactory(role='customer')
        self.cafe = CafeFactory(submitted_by=self.owner, publication_status='published')
        BusinessMembershipFactory(cafe=self.cafe, user=self.owner, role='owner')

    def test_review_create_rating_validation_and_ownership(self):
        self.client.force_authenticate(user=self.customer)

        # Invalid rating rejected
        bad = self.client.post(
            f'/api/v1/cafes/{self.cafe.id}/reviews/',
            {'rating': 6, 'review_text': 'Invalid rating'},
            format='json',
        )
        self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid review accepted
        good = self.client.post(
            f'/api/v1/cafes/{self.cafe.id}/reviews/',
            {'rating': 5, 'review_text': 'Great espresso.'},
            format='json',
        )
        self.assertEqual(good.status_code, status.HTTP_201_CREATED)
        review_id = good.data['id']

        # Other user cannot edit or delete
        self.client.force_authenticate(user=self.other_customer)
        forbid_edit = self.client.patch(
            f'/api/v1/reviews/{review_id}/',
            {'review_text': 'Hijacked'},
            format='json',
        )
        self.assertEqual(forbid_edit.status_code, status.HTTP_403_FORBIDDEN)

        # Author can update
        self.client.force_authenticate(user=self.customer)
        upd = self.client.patch(
            f'/api/v1/reviews/{review_id}/',
            {'rating': 4, 'review_text': 'Updated review.'},
            format='json',
        )
        self.assertEqual(upd.status_code, status.HTTP_200_OK)

        # Owner can respond when entitled (give premium plan)
        premium = SubscriptionPlanFactory(
            code='premium_business',
            name='Premium Business',
            price=1000,
            default_privileges={'review_reply': True},
        )
        SubscriptionFactory(cafe=self.cafe, plan=premium, status='active', is_active=True)
        self.client.force_authenticate(user=self.owner)
        resp = self.client.post(
            f'/api/v1/reviews/{review_id}/respond/',
            {'response_text': 'Thank you for visiting!'},
            format='json',
        )
        self.assertIn(resp.status_code, (status.HTTP_200_OK, status.HTTP_201_CREATED))


@override_settings(TURNSTILE_ENABLED=False)
class BusinessDashboardAndPaymentVerificationTests(APITestCase):
    def setUp(self):
        self.client = APIClient()
        self.owner = UserFactory(role='operator')
        self.customer = UserFactory(role='customer')
        self.admin = UserFactory(role='admin', is_staff=True, is_superuser=True)
        self.cafe = CafeFactory(submitted_by=self.owner, publication_status='published')
        BusinessMembershipFactory(cafe=self.cafe, user=self.owner, role='owner')

    def test_business_dashboard_authorization_and_notifications(self):
        unauth = self.client.get('/api/v1/business/dashboard/')
        self.assertEqual(unauth.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.force_authenticate(user=self.customer)
        cust_dash = self.client.get('/api/v1/business/dashboard/')
        self.assertEqual(cust_dash.status_code, status.HTTP_200_OK)
        self.assertEqual(cust_dash.data['managed_cafes'], [])

        notif = NotificationFactory(recipient=self.owner)
        self.client.force_authenticate(user=self.owner)
        dash = self.client.get('/api/v1/business/dashboard/')
        self.assertEqual(dash.status_code, status.HTTP_200_OK)

        nlist = self.client.get('/api/v1/notifications/')
        self.assertEqual(nlist.status_code, status.HTTP_200_OK)
        mark = self.client.post(f'/api/v1/notifications/{notif.id}/read/')
        self.assertEqual(mark.status_code, status.HTTP_200_OK)

    def test_admin_only_payment_verification_and_non_admin_blocked(self):
        plan = SubscriptionPlanFactory(code='featured_showcase', name='Featured Showcase', price=500)
        sub = SubscriptionFactory(cafe=self.cafe, plan=plan, status='pending', is_active=False)
        SubscriptionPaymentFactory(subscription=sub, cafe=self.cafe, amount_npr=500, verification_status='PENDING')

        # Owner cannot verify their own payment
        self.client.force_authenticate(user=self.owner)
        forbid = self.client.post(f'/api/v1/admin-api/subscriptions/{sub.id}/verify/')
        self.assertEqual(forbid.status_code, status.HTTP_403_FORBIDDEN)

        # Admin can verify
        self.client.force_authenticate(user=self.admin)
        ok = self.client.post(
            f'/api/v1/admin-api/subscriptions/{sub.id}/verify/',
            {'decision': 'approve', 'payment_reference': 'FONEPAY-VERIFIED-001'},
            format='json',
        )
        self.assertEqual(ok.status_code, status.HTTP_200_OK)
        sub.refresh_from_db()
        self.assertTrue(sub.is_active)
        self.assertEqual(sub.status, 'active')
