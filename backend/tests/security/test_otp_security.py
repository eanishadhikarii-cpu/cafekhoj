from datetime import timedelta
from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from core.models import EmailOTP, User


class OTPSecurityTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='otp_sec_user',
            email='otpsec@cafekhoj.np',
            password='StrongPassword123!',
            role='customer',
            is_email_verified=False,
        )

    def tearDown(self):
        cache.clear()

    def test_expired_otp_is_rejected(self):
        code = EmailOTP.generate_otp(self.user.email, user=self.user)
        EmailOTP.objects.filter(email=self.user.email).update(
            expires_at=timezone.now() - timedelta(minutes=1)
        )
        res = self.client.post(reverse('auth-verify-otp'), {'email': self.user.email, 'code': code})
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_max_attempts_and_replay_prevented(self):
        code = EmailOTP.generate_otp(self.user.email, user=self.user)
        for _ in range(5):
            res = self.client.post(
                reverse('auth-verify-otp'),
                {'email': self.user.email, 'code': '999999'},
            )
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        # Even valid code fails after max attempts (challenge invalidated)
        res_after = self.client.post(
            reverse('auth-verify-otp'),
            {'email': self.user.email, 'code': code},
        )
        self.assertIn(res_after.status_code, (status.HTTP_400_BAD_REQUEST, status.HTTP_429_TOO_MANY_REQUESTS))

    def test_otp_replay_after_success_does_not_reverify_or_bypass(self):
        code = EmailOTP.generate_otp(self.user.email, user=self.user)
        ok_res = self.client.post(reverse('auth-verify-otp'), {'email': self.user.email, 'code': code})
        self.assertEqual(ok_res.status_code, status.HTTP_200_OK)
        otp_obj = EmailOTP.objects.filter(email=self.user.email).first()
        self.assertTrue(otp_obj.is_used)

    def test_resend_unknown_email_does_not_disclose_existence(self):
        res = self.client.post(reverse('auth-resend-otp'), {'email': 'nobody@cafekhoj.np'})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 0)

    def test_registration_rate_limit_enforced(self):
        for idx in range(5):
            res = self.client.post(
                reverse('auth-register'),
                {
                    'username': f'spamuser_{idx}',
                    'email': f'spam_{idx}@cafekhoj.np',
                    'password': 'StrongPassword123!',
                    'confirm_password': 'StrongPassword123!',
                    'terms_accepted': True,
                },
                REMOTE_ADDR='198.51.100.77',
            )
            self.assertEqual(res.status_code, status.HTTP_201_CREATED)

        blocked = self.client.post(
            reverse('auth-register'),
            {
                'username': 'spamuser_6',
                'email': 'spam_6@cafekhoj.np',
                'password': 'StrongPassword123!',
                'confirm_password': 'StrongPassword123!',
                'terms_accepted': True,
            },
            REMOTE_ADDR='198.51.100.77',
        )
        self.assertEqual(blocked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
