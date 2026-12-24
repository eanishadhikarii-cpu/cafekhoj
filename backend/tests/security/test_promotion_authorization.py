from datetime import timedelta
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from business.models import BusinessMembership, Promotion, Subscription, SubscriptionPlan
from cafes.models import Cafe
from core.models import Location, PlatformAdministrator, User


class PromotionAuthorizationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.location = Location.objects.create(city='Damak', district='Jhapa', province='Koshi Province', country='Nepal')

        self.admin = User.objects.create_superuser(
            username='promo_admin', email='promoadmin@cafekhoj.np', password='AdminPassword123!', role='admin', is_email_verified=True
        )
        PlatformAdministrator.objects.create(user=self.admin, is_primary=True)

        self.op_a = User.objects.create_user(
            username='promo_op_a', email='promoa@cafekhoj.np', password='Password123!', role='operator', is_email_verified=True
        )
        self.op_b = User.objects.create_user(
            username='promo_op_b', email='promob@cafekhoj.np', password='Password123!', role='operator', is_email_verified=True
        )

        self.cafe_a = Cafe.objects.create(
            name='Promo Cafe A', slug='promo-cafe-a', description='A', address='Addr A',
            location=self.location, latitude=26.66, longitude=87.70, publication_status='published'
        )
        self.cafe_b = Cafe.objects.create(
            name='Promo Cafe B', slug='promo-cafe-b', description='B', address='Addr B',
            location=self.location, latitude=26.67, longitude=87.71, publication_status='published'
        )
        BusinessMembership.objects.create(user=self.op_a, cafe=self.cafe_a, role='owner')
        BusinessMembership.objects.create(user=self.op_b, cafe=self.cafe_b, role='owner')

        now = timezone.now()
        self.promo_b_draft = Promotion.objects.create(
            cafe=self.cafe_b, title='Secret Draft Promo B', description='Private',
            start_at=now, end_at=now + timedelta(days=7), status='draft',
        )
        self.promo_b_active = Promotion.objects.create(
            cafe=self.cafe_b, title='Public Active Promo B', description='Public',
            start_at=now, end_at=now + timedelta(days=7), status='active',
        )

    def test_operator_a_cannot_view_cafe_b_draft_promotions_via_query_param(self):
        self.client.force_authenticate(user=self.op_a)
        res = self.client.get(f"{reverse('business-promotions')}?cafe_id={self.cafe_b.id}")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        items = res.data['results'] if isinstance(res.data, dict) and 'results' in res.data else res.data
        titles = [p['title'] for p in items]
        self.assertNotIn('Secret Draft Promo B', titles)
        self.assertIn('Public Active Promo B', titles)

    def test_operator_b_sees_own_draft_promotions(self):
        self.client.force_authenticate(user=self.op_b)
        res = self.client.get(f"{reverse('business-promotions')}?cafe_id={self.cafe_b.id}")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        items = res.data['results'] if isinstance(res.data, dict) and 'results' in res.data else res.data
        titles = [p['title'] for p in items]
        self.assertIn('Secret Draft Promo B', titles)

    def test_operator_a_cannot_modify_or_delete_cafe_b_promotion(self):
        self.client.force_authenticate(user=self.op_a)
        patch_res = self.client.patch(
            reverse('business-promotion-detail', kwargs={'pk': self.promo_b_draft.id}),
            {'title': 'Tampered'},
        )
        self.assertEqual(patch_res.status_code, status.HTTP_403_FORBIDDEN)

        del_res = self.client.delete(
            reverse('business-promotion-detail', kwargs={'pk': self.promo_b_active.id})
        )
        self.assertEqual(del_res.status_code, status.HTTP_403_FORBIDDEN)

    def test_operator_without_entitlement_cannot_create_sponsored_promo(self):
        free_plan = SubscriptionPlan.objects.create(
            name='Free Explorer', code='free', price=0, duration_days=30,
            default_privileges={'promotional_banner': False, 'homepage_promotion': False},
        )
        Subscription.objects.create(cafe=self.cafe_a, plan=free_plan, status='active', is_active=True)

        self.client.force_authenticate(user=self.op_a)
        now = timezone.now()
        res = self.client.post(
            reverse('business-promotions'),
            {
                'cafe': self.cafe_a.id,
                'title': 'Unauthorized Banner',
                'description': 'Test',
                'start_at': now.isoformat(),
                'end_at': (now + timedelta(days=5)).isoformat(),
                'is_sponsored': True,
            },
        )
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_can_access_all_promotions(self):
        self.client.force_authenticate(user=self.admin)
        res = self.client.get(reverse('business-promotions'))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        items = res.data['results'] if isinstance(res.data, dict) and 'results' in res.data else res.data
        self.assertGreaterEqual(len(items), 2)
