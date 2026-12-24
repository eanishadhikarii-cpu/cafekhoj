from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from core.models import User


class LoginSecurityTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='login_sec_user',
            email='loginsec@cafekhoj.np',
            password='ValidPassword123!',
            role='customer',
            is_email_verified=True,
        )

    def tearDown(self):
        cache.clear()

    def test_valid_login_sets_httponly_cookies_and_allows_logout(self):
        res = self.client.post(
            reverse('auth-login'),
            {'username': 'loginsec@cafekhoj.np', 'password': 'ValidPassword123!'},
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('cafekhoj_access', res.cookies)
        self.assertIn('cafekhoj_refresh', res.cookies)
        self.assertTrue(res.cookies['cafekhoj_access']['httponly'])
        self.assertTrue(res.cookies['cafekhoj_refresh']['httponly'])

        refresh_val = res.data['refresh']
        logout_res = self.client.post(reverse('auth-logout'), {'refresh': refresh_val})
        self.assertEqual(logout_res.status_code, status.HTTP_200_OK)
        self.assertEqual(logout_res.cookies['cafekhoj_access'].value, '')
        self.assertEqual(logout_res.cookies['cafekhoj_refresh'].value, '')

        # Refresh token replay after logout must fail
        replay_res = self.client.post(reverse('token-refresh'), {'refresh': refresh_val})
        self.assertEqual(replay_res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_repeated_failed_logins_trigger_429_and_progressive_lockout(self):
        for _ in range(4):
            res = self.client.post(
                reverse('auth-login'),
                {'username': 'loginsec@cafekhoj.np', 'password': 'WrongPassword!'},
            )
            self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

        # 5th failed attempt hits progressive lockout / rate limit -> 429
        locked_res = self.client.post(
            reverse('auth-login'),
            {'username': 'loginsec@cafekhoj.np', 'password': 'WrongPassword!'},
        )
        self.assertEqual(locked_res.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn('Retry-After', locked_res)

    def test_different_ip_can_still_login_below_distributed_threshold(self):
        for _ in range(5):
            self.client.post(
                reverse('auth-login'),
                {'username': 'loginsec@cafekhoj.np', 'password': 'WrongPassword!'},
                REMOTE_ADDR='198.51.100.10',
            )
        # Legitimate user on another IP is not permanently locked out by 5 attacker failures
        ok_res = self.client.post(
            reverse('auth-login'),
            {'username': 'loginsec@cafekhoj.np', 'password': 'ValidPassword123!'},
            REMOTE_ADDR='203.0.113.25',
        )
        self.assertEqual(ok_res.status_code, status.HTTP_200_OK)
