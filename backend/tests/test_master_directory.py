from django.test import override_settings
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from business.models import BusinessClaim, BusinessMembership, Subscription, SubscriptionPayment
from cafes.models import BusinessStatusHistory, Cafe, CafePhoto
from reviews.models import Review
from tests.factories import (
    CafeFactory,
    LocationFactory,
    ReviewFactory,
    SubscriptionFactory,
    SubscriptionPaymentFactory,
    SubscriptionPlanFactory,
    UserFactory,
)


@override_settings(TURNSTILE_ENABLED=False)
class MasterBusinessDirectoryTests(APITestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = UserFactory(role='admin', is_staff=True, is_superuser=True)
        self.owner = UserFactory(role='operator')
        self.customer = UserFactory(role='customer')
        self.loc_birtamode = LocationFactory(city='Birtamode', district='Jhapa')
        self.loc_damak = LocationFactory(city='Damak', district='Jhapa')

    def test_directory_create_defaults_unverified_and_detects_duplicates(self):
        self.client.force_authenticate(user=self.admin)
        payload = {
            'name': 'Jhapa Chiya Pasal',
            'address': 'Mukti Chowk, Ward 5',
            'city': 'Birtamode',
            'district': 'Jhapa',
            'municipality': 'Birtamode Municipality',
            'ward_number': 5,
            'business_type': 'tea_shop',
            'subcategory': 'Masala Chiya',
            'phone': '+977-9811112222',
            'latitude': '26.643800',
            'longitude': '87.989600',
            'description': 'Traditional Nepali tea shop.',
            'data_source': 'public_directory',
        }
        res = self.client.post('/api/v1/admin-api/directory/businesses/', payload, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data['listing_status'], 'UNVERIFIED')
        self.assertEqual(res.data['operational_status'], 'ACTIVE')
        self.assertEqual(res.data['business_type'], 'tea_shop')
        self.assertIsNotNone(res.data['directory_uuid'])
        self.assertRegex(res.data['cafe_code'], r'^CK-\d{6}$')

        # Duplicate phone/address triggers 409 conflict
        dup = self.client.post('/api/v1/admin-api/directory/businesses/', payload, format='json')
        self.assertEqual(dup.status_code, status.HTTP_409_CONFLICT)

    def test_claim_approval_sets_claimed_separate_from_verified(self):
        cafe = CafeFactory(
            location=self.loc_birtamode,
            name='Damak Bakery',
            business_type='bakery',
            listing_status='UNVERIFIED',
            verification_status='unverified',
        )
        # Customer submits claim
        self.client.force_authenticate(user=self.customer)
        claim_res = self.client.post(
            '/api/v1/business-claims/',
            {
                'cafe': cafe.id,
                'business_role': 'Owner / Founder',
                'contact_phone': '9800001111',
                'contact_email': 'owner@damakbakery.np',
                'evidence_reference': 'PAN 601234567',
            },
            format='json',
        )
        self.assertEqual(claim_res.status_code, status.HTTP_201_CREATED)
        claim_id = claim_res.data['id']

        # Admin approves claim -> CLAIMED (not automatically VERIFIED)
        self.client.force_authenticate(user=self.admin)
        approve_res = self.client.post(
            f'/api/v1/admin-api/claims/{claim_id}/review/',
            {'decision': 'approve', 'admin_notes': 'Ownership verified via PAN.'},
            format='json',
        )
        self.assertEqual(approve_res.status_code, status.HTTP_200_OK)
        cafe.refresh_from_db()
        self.assertEqual(cafe.listing_status, 'CLAIMED')
        self.assertEqual(cafe.verification_status, 'unverified')
        self.assertTrue(BusinessMembership.objects.filter(cafe=cafe, user=self.customer).exists())

        # Admin explicitly verifies -> VERIFIED
        ver_res = self.client.post(
            f'/api/v1/admin-api/directory/businesses/{cafe.id}/status/',
            {'listing_status': 'VERIFIED', 'reason': 'Site inspection passed'},
            format='json',
        )
        self.assertEqual(ver_res.status_code, status.HTTP_200_OK)
        cafe.refresh_from_db()
        self.assertEqual(cafe.listing_status, 'VERIFIED')
        self.assertEqual(cafe.verification_status, 'verified')
        self.assertEqual(cafe.verified_by, self.admin)
        self.assertEqual(BusinessStatusHistory.objects.filter(cafe=cafe).count(), 2)

    def test_claim_rejection_reverts_claimed_to_unverified(self):
        cafe = CafeFactory(location=self.loc_damak, listing_status='CLAIMED')
        claim = BusinessClaim.objects.create(
            cafe=cafe,
            claimant=self.customer,
            contact_phone='9800002222',
            contact_email='c@test.np',
            evidence_reference='Invalid doc',
            status='pending',
        )
        self.client.force_authenticate(user=self.admin)
        res = self.client.post(
            f'/api/v1/admin-api/claims/{claim.id}/review/',
            {'decision': 'reject', 'rejection_reason': 'Fraudulent claim'},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        cafe.refresh_from_db()
        self.assertEqual(cafe.listing_status, 'UNVERIFIED')

    def test_public_discovery_includes_unverified_and_excludes_archived(self):
        CafeFactory(name='Unverified Spot', location=self.loc_birtamode, listing_status='UNVERIFIED', business_type='khaja_ghar')
        CafeFactory(name='Claimed Spot', location=self.loc_damak, listing_status='CLAIMED', business_type='bakery')
        CafeFactory(name='Archived Spot', location=self.loc_birtamode, operational_status='ARCHIVED')

        res = self.client.get('/api/v1/cafes/')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        names = [c['name'] for c in res.data['results']]
        self.assertIn('Unverified Spot', names)
        self.assertIn('Claimed Spot', names)
        self.assertNotIn('Archived Spot', names)

        # Filter by listing_status & business_type
        unv = self.client.get('/api/v1/cafes/?listing_status=UNVERIFIED&business_type=khaja_ghar')
        self.assertEqual(len(unv.data['results']), 1)
        self.assertEqual(unv.data['results'][0]['name'], 'Unverified Spot')

    def test_directory_and_subscription_independence(self):
        cafe = CafeFactory(location=self.loc_birtamode, listing_status='UNVERIFIED', verification_status='unverified')
        plan = SubscriptionPlanFactory(code='premium_business', name='Premium Business', price=1000)
        SubscriptionFactory(cafe=cafe, plan=plan, status='active', is_active=True)

        cafe.refresh_from_db()
        self.assertEqual(cafe.listing_status, 'UNVERIFIED')
        self.assertEqual(cafe.verification_status, 'unverified')

    def test_csv_import_forces_unverified_and_export_and_template_work(self):
        self.client.force_authenticate(user=self.admin)
        csv_text = (
            "name,address,city,district,business_type,latitude,longitude,price_range,data_source\n"
            "Damak Juice Corner,Belbari Road,Damak,Jhapa,juice_bar,26.661200,87.694500,budget,public_directory\n"
        )
        imp = self.client.post('/api/v1/admin-api/import/', {'csv_text': csv_text, 'dry_run': 'false'}, format='json')
        self.assertEqual(imp.status_code, status.HTTP_200_OK)
        self.assertEqual(imp.data['records_created'], 1)
        imported = Cafe.objects.get(name='Damak Juice Corner')
        self.assertEqual(imported.listing_status, 'UNVERIFIED')
        self.assertEqual(imported.verification_status, 'unverified')
        self.assertEqual(imported.business_type, 'juice_bar')

        exp = self.client.get('/api/v1/admin-api/directory/export-csv/')
        self.assertEqual(exp.status_code, status.HTTP_200_OK)
        self.assertIn('Damak Juice Corner', exp.content.decode('utf-8'))

        tpl = self.client.get('/api/v1/admin-api/directory/csv-template/')
        self.assertEqual(tpl.status_code, status.HTTP_200_OK)
        self.assertIn('business_type', tpl.content.decode('utf-8'))

    def test_security_non_admin_cannot_verify_or_change_listing_status(self):
        cafe = CafeFactory(location=self.loc_birtamode, listing_status='UNVERIFIED')
        BusinessMembership.objects.create(cafe=cafe, user=self.owner, role='owner')

        self.client.force_authenticate(user=self.owner)
        # Cannot hit admin directory endpoints
        self.assertEqual(self.client.get('/api/v1/admin-api/directory/overview/').status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.post(
                f'/api/v1/admin-api/directory/businesses/{cafe.id}/status/',
                {'listing_status': 'VERIFIED'},
                format='json',
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Cannot mass-assign listing_status or verification_status via CafeUpdateView
        upd = self.client.patch(
            f'/api/v1/cafes/{cafe.id}/update/',
            {'listing_status': 'VERIFIED', 'verification_status': 'verified', 'tagline': 'Legit edit'},
            format='json',
        )
        self.assertEqual(upd.status_code, status.HTTP_200_OK)
        cafe.refresh_from_db()
        self.assertEqual(cafe.listing_status, 'UNVERIFIED')
        self.assertEqual(cafe.verification_status, 'unverified')
        self.assertEqual(cafe.tagline, 'Legit edit')

    def test_admin_overview_and_merge_duplicate(self):
        c_primary = CafeFactory(name='Primary Cafe', location=self.loc_birtamode, listing_status='VERIFIED')
        c_dup = CafeFactory(name='Duplicate Cafe', location=self.loc_damak, listing_status='UNVERIFIED')
        self.client.force_authenticate(user=self.admin)

        ov = self.client.get('/api/v1/admin-api/directory/overview/')
        self.assertEqual(ov.status_code, status.HTTP_200_OK)
        self.assertEqual(ov.data['total_businesses'], 2)
        self.assertEqual(ov.data['verified_businesses'], 1)
        self.assertEqual(ov.data['unverified_businesses'], 1)

        merge = self.client.post(
            f'/api/v1/admin-api/directory/businesses/{c_dup.id}/merge/',
            {'target_id': c_primary.id},
            format='json',
        )
        self.assertEqual(merge.status_code, status.HTTP_200_OK)
        c_dup.refresh_from_db()
        self.assertEqual(c_dup.operational_status, 'ARCHIVED')
        self.assertEqual(c_dup.merged_into_id, c_primary.id)

    def test_bulk_status_verified_to_claimed_syncs_verification_status(self):
        cafe = CafeFactory(location=self.loc_birtamode, listing_status='VERIFIED', verification_status='verified')
        self.client.force_authenticate(user=self.admin)
        res = self.client.post(
            '/api/v1/admin-api/directory/bulk-status/',
            {'cafe_ids': [cafe.id], 'listing_status': 'CLAIMED', 'reason': 'Audit bulk transition'},
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        cafe.refresh_from_db()
        self.assertEqual(cafe.listing_status, 'CLAIMED')
        self.assertEqual(cafe.verification_status, 'unverified')

    def test_merge_preserves_reviews_subscriptions_payments_photos_and_recalculates_rating(self):
        c_primary = CafeFactory(name='Primary Spot', location=self.loc_birtamode, listing_status='VERIFIED')
        c_dup = CafeFactory(name='Dup Spot', location=self.loc_birtamode, listing_status='UNVERIFIED')
        ReviewFactory(cafe=c_dup, user=self.customer, rating=4, moderation_status='published')
        CafePhoto.objects.create(cafe=c_dup, image_url='https://res.cloudinary.com/demo/image/upload/sample.avif')
        plan = SubscriptionPlanFactory(code='featured_showcase', name='Featured', price=500)
        sub = SubscriptionFactory(cafe=c_dup, plan=plan, status='active', is_active=True)
        pay = SubscriptionPaymentFactory(subscription=sub, cafe=c_dup, amount_npr=500, verification_status='VERIFIED')

        self.client.force_authenticate(user=self.admin)
        bad = self.client.post(
            f'/api/v1/admin-api/directory/businesses/{c_dup.id}/merge/',
            {'target_id': 'not-an-int'},
            format='json',
        )
        self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST)

        ok = self.client.post(
            f'/api/v1/admin-api/directory/businesses/{c_dup.id}/merge/',
            {'target_id': c_primary.id},
            format='json',
        )
        self.assertEqual(ok.status_code, status.HTTP_200_OK)
        c_primary.refresh_from_db()
        sub.refresh_from_db()
        pay.refresh_from_db()
        self.assertEqual(c_primary.review_count, 1)
        self.assertEqual(float(c_primary.average_rating), 4.0)
        self.assertEqual(sub.cafe_id, c_primary.id)
        self.assertEqual(pay.cafe_id, c_primary.id)
        self.assertEqual(CafePhoto.objects.filter(cafe=c_primary).count(), 1)

        # Re-merging an already archived/merged source is rejected
        again = self.client.post(
            f'/api/v1/admin-api/directory/businesses/{c_dup.id}/merge/',
            {'target_id': c_primary.id},
            format='json',
        )
        self.assertEqual(again.status_code, status.HTTP_400_BAD_REQUEST)

    def test_archived_excluded_from_nearby_and_global_search(self):
        CafeFactory(
            name='Visible Nearby Spot',
            location=self.loc_birtamode,
            latitude='26.634300',
            longitude='87.986300',
            operational_status='ACTIVE',
        )
        CafeFactory(
            name='Archived Nearby Spot',
            location=self.loc_birtamode,
            latitude='26.634300',
            longitude='87.986300',
            operational_status='ARCHIVED',
        )

        nearby = self.client.get('/api/v1/cafes/nearby/?lat=26.6343&lng=87.9863&radius=5')
        self.assertEqual(nearby.status_code, status.HTTP_200_OK)
        nearby_names = [c['name'] for c in nearby.data]
        self.assertIn('Visible Nearby Spot', nearby_names)
        self.assertNotIn('Archived Nearby Spot', nearby_names)

        search = self.client.get('/api/v1/search/?q=Nearby%20Spot')
        self.assertEqual(search.status_code, status.HTTP_200_OK)
        search_names = [c['name'] for c in search.data['cafes']]
        self.assertIn('Visible Nearby Spot', search_names)
        self.assertNotIn('Archived Nearby Spot', search_names)

    def test_csv_export_neutralizes_formula_injection_and_blocks_non_admin(self):
        CafeFactory(name='=CMD("calc")', location=self.loc_birtamode)
        self.client.force_authenticate(user=self.customer)
        self.assertEqual(self.client.get('/api/v1/admin-api/directory/export-csv/').status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.admin)
        exp = self.client.get('/api/v1/admin-api/directory/export-csv/')
        self.assertEqual(exp.status_code, status.HTTP_200_OK)
        self.assertIn("'=CMD(", exp.content.decode('utf-8'))

    def test_duplicate_pending_claim_rejected_and_permanently_closed_transition(self):
        cafe = CafeFactory(location=self.loc_birtamode, listing_status='UNVERIFIED')
        self.client.force_authenticate(user=self.customer)
        payload = {
            'cafe': cafe.id,
            'business_role': 'Owner',
            'contact_phone': '9800001234',
            'contact_email': 'owner@spot.np',
            'evidence_reference': 'PAN 999888777',
        }
        first = self.client.post('/api/v1/business-claims/', payload, format='json')
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        second = self.client.post('/api/v1/business-claims/', payload, format='json')
        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)

        self.client.force_authenticate(user=self.admin)
        closed = self.client.post(
            f'/api/v1/admin-api/directory/businesses/{cafe.id}/status/',
            {'operational_status': 'PERMANENTLY_CLOSED', 'reason': 'Closed permanently'},
            format='json',
        )
        self.assertEqual(closed.status_code, status.HTTP_200_OK)
        cafe.refresh_from_db()
        self.assertEqual(cafe.operational_status, 'PERMANENTLY_CLOSED')
        self.assertEqual(cafe.verification_status, 'permanently_closed')
        self.assertTrue(
            BusinessStatusHistory.objects.filter(cafe=cafe, new_status='PERMANENTLY_CLOSED').exists()
        )
