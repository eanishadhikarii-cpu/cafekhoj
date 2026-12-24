from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from business.models import BusinessMembership
from cafes.models import Cafe, MenuCategory, MenuItem
from core.models import Location, PlatformAdministrator, User


class MenuItemAuthorizationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.location = Location.objects.create(city='Birtamode', district='Jhapa', province='Koshi Province', country='Nepal')

        self.admin = User.objects.create_superuser(
            username='menu_admin', email='menuadmin@cafekhoj.np', password='AdminPassword123!', role='admin', is_email_verified=True
        )
        PlatformAdministrator.objects.create(user=self.admin, is_primary=True)

        self.op_a = User.objects.create_user(
            username='op_a', email='opa@cafekhoj.np', password='Password123!', role='operator', is_email_verified=True
        )
        self.op_b = User.objects.create_user(
            username='op_b', email='opb@cafekhoj.np', password='Password123!', role='operator', is_email_verified=True
        )

        self.cafe_a = Cafe.objects.create(
            name='Cafe A', slug='cafe-a', description='A', address='Addr A',
            location=self.location, latitude=26.64, longitude=87.99, publication_status='published'
        )
        self.cafe_b = Cafe.objects.create(
            name='Cafe B', slug='cafe-b', description='B', address='Addr B',
            location=self.location, latitude=26.65, longitude=87.98, publication_status='published'
        )

        BusinessMembership.objects.create(user=self.op_a, cafe=self.cafe_a, role='owner')
        BusinessMembership.objects.create(user=self.op_b, cafe=self.cafe_b, role='owner')

        self.cat_a = MenuCategory.objects.create(cafe=self.cafe_a, name='Coffee A')
        self.cat_b = MenuCategory.objects.create(cafe=self.cafe_b, name='Coffee B')

        self.item_a = MenuItem.objects.create(cafe=self.cafe_a, menu_category=self.cat_a, name='Latte A', price=250)
        self.item_b = MenuItem.objects.create(cafe=self.cafe_b, menu_category=self.cat_b, name='Latte B', price=280)

    def test_operator_a_cannot_modify_cafe_b_menu_item(self):
        self.client.force_authenticate(user=self.op_a)
        res = self.client.patch(
            reverse('menu-item-detail', kwargs={'pk': self.item_b.id}),
            {'name': 'Hijacked Latte'},
        )
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

        del_res = self.client.delete(reverse('menu-item-detail', kwargs={'pk': self.item_b.id}))
        self.assertEqual(del_res.status_code, status.HTTP_403_FORBIDDEN)

    def test_operator_a_cannot_transfer_own_item_to_cafe_b_idor(self):
        self.client.force_authenticate(user=self.op_a)
        res = self.client.patch(
            reverse('menu-item-detail', kwargs={'pk': self.item_a.id}),
            {'cafe': self.cafe_b.id},
        )
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)
        self.item_a.refresh_from_db()
        self.assertEqual(self.item_a.cafe_id, self.cafe_a.id)

    def test_operator_a_can_create_and_update_own_cafe_item(self):
        self.client.force_authenticate(user=self.op_a)
        create_res = self.client.post(
            reverse('menu-item-list-create'),
            {'cafe': self.cafe_a.id, 'name': 'Mocha A', 'price': 300},
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)

        upd_res = self.client.patch(
            reverse('menu-item-detail', kwargs={'pk': self.item_a.id}),
            {'name': 'Updated Latte A', 'price': 260},
        )
        self.assertEqual(upd_res.status_code, status.HTTP_200_OK)

    def test_platform_admin_can_perform_authorized_operation(self):
        self.client.force_authenticate(user=self.admin)
        res = self.client.patch(
            reverse('menu-item-detail', kwargs={'pk': self.item_a.id}),
            {'name': 'Admin Curated Latte'},
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
