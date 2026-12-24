from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from core.models import PlatformAdministrator, User


class AdminAccessControlTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.customer = User.objects.create_user(
            username='cust_sec', email='custsec@cafekhoj.np', password='Password123!', role='customer', is_email_verified=True
        )
        self.operator = User.objects.create_user(
            username='op_sec', email='opsec@cafekhoj.np', password='Password123!', role='operator', is_email_verified=True
        )
        self.admin = User.objects.create_superuser(
            username='adm_sec', email='admsec@cafekhoj.np', password='AdminPassword123!', role='admin', is_email_verified=True
        )
        PlatformAdministrator.objects.create(user=self.admin, is_primary=True)

    def test_self_registration_cannot_create_admin_account(self):
        res = self.client.post(
            reverse('auth-register'),
            {
                'username': 'wannabe_admin',
                'email': 'wannabe@cafekhoj.np',
                'password': 'StrongPassword123!',
                'confirm_password': 'StrongPassword123!',
                'role': 'admin',
                'terms_accepted': True,
            },
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_non_admins_blocked_from_admin_endpoints(self):
        admin_urls = [
            reverse('admin-api-dashboard'),
            reverse('admin-sub-overview'),
            reverse('audit-logs-list'),
            reverse('admin-platform-users'),
        ]
        for user in (self.customer, self.operator):
            self.client.force_authenticate(user=user)
            for url in admin_urls:
                res = self.client.get(url)
                self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.admin)
        for url in admin_urls:
            res = self.client.get(url)
            self.assertEqual(res.status_code, status.HTTP_200_OK)
            self.assertIn('Content-Security-Policy', res)
            self.assertIn('Permissions-Policy', res)
            self.assertIn('Referrer-Policy', res)
