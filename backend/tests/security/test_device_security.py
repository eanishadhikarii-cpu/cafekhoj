from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from core.models import AuditLog, DeviceAuthorizationRequest, DeviceSession, PasswordResetChallenge, User


class DeviceSecurityTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.operator = User.objects.create_user(
            username='dev_op', email='devop@cafekhoj.np', password='OpPassword123!', role='operator', is_email_verified=True
        )
        self.other_user = User.objects.create_user(
            username='dev_other', email='devother@cafekhoj.np', password='OpPassword123!', role='operator', is_email_verified=True
        )

    def tearDown(self):
        cache.clear()

    def test_second_device_blocked_and_audit_logged(self):
        res1 = self.client.post(
            reverse('auth-login'),
            {'username': 'devop@cafekhoj.np', 'password': 'OpPassword123!', 'device_id': 'dev_primary_1'},
        )
        self.assertEqual(res1.status_code, status.HTTP_200_OK)

        res2 = self.client.post(
            reverse('auth-login'),
            {'username': 'devop@cafekhoj.np', 'password': 'OpPassword123!', 'device_id': 'dev_spoof_2'},
        )
        self.assertEqual(res2.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(AuditLog.objects.filter(actor_user=self.operator, action='device_authorization_requested').exists())

    def test_operator_cannot_deauthorize_another_users_device(self):
        other_session = DeviceSession.objects.create(user=self.other_user, device_id='other_dev', device_name='Other')
        self.client.force_authenticate(user=self.operator)
        res = self.client.post(reverse('operator-device-deauthorize', kwargs={'pk': other_session.id}))
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_non_admin_cannot_approve_device_authorization_request(self):
        req = DeviceAuthorizationRequest.objects.create(user=self.operator, device_id='new_dev', device_name='Phone')
        self.client.force_authenticate(user=self.operator)
        res = self.client.post(reverse('admin-device-review', kwargs={'pk': req.id}), {'decision': 'approve'})
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_password_reset_invalidates_active_device_sessions_and_jwts(self):
        login_res = self.client.post(
            reverse('auth-login'),
            {'username': 'devop@cafekhoj.np', 'password': 'OpPassword123!', 'device_id': 'dev_primary_1'},
        )
        access = login_res.data['access']
        _, reset_code = PasswordResetChallenge.issue(self.operator)

        reset_res = self.client.post(
            reverse('password-reset-confirm'),
            {
                'email': 'devop@cafekhoj.np',
                'code': reset_code,
                'password': 'NewStrongPassword123!',
                'confirm_password': 'NewStrongPassword123!',
            },
        )
        self.assertEqual(reset_res.status_code, status.HTTP_200_OK)
        self.assertFalse(DeviceSession.objects.filter(user=self.operator, is_active=True).exists())

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')
        me_res = self.client.get(reverse('auth-me'))
        self.assertEqual(me_res.status_code, status.HTTP_401_UNAUTHORIZED)
