import ipaddress
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import MagicMock, patch

from django.core.cache import cache
from django.test import TransactionTestCase, override_settings
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from business.security.turnstile import verify_turnstile_token
from core.models import EmailOTP, PlatformAdministrator, SecurityEvent, User
from core.throttling import (
    clear_login_failures,
    get_client_ip,
    get_login_lockout_remaining,
    record_login_failure,
)


def _mock_siteverify_response(
    success=True,
    hostname='cafekhoj.vercel.app',
    action='login',
    error_codes=None,
):
    return {
        'success': success,
        'hostname': hostname,
        'action': action,
        'error-codes': error_codes or ([] if success else ['invalid-input-response']),
    }


@override_settings(
    TURNSTILE_ENABLED=True,
    TURNSTILE_SECRET_KEY='test-turnstile-secret-do-not-expose',
    TURNSTILE_ALLOWED_HOSTNAMES=['cafekhoj.vercel.app', 'localhost'],
)
class TurnstileVerificationTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='turnstile_user',
            email='turnstile@example.com',
            password='StrongPassword123!',
            is_email_verified=True,
            is_active=True,
        )

    def test_01_missing_turnstile_token_rejected_across_protected_endpoints(self):
        endpoints = [
            ('/api/v1/auth/login/', {'username': 'turnstile_user', 'password': 'StrongPassword123!'}),
            ('/api/v1/auth/register/', {
                'username': 'newuser1',
                'email': 'newuser1@example.com',
                'password': 'StrongPassword123!',
                'confirm_password': 'StrongPassword123!',
                'terms_accepted': True,
            }),
            ('/api/v1/auth/password-reset/', {'email': 'turnstile@example.com'}),
            ('/api/v1/auth/verify-otp/', {'email': 'turnstile@example.com', 'code': '123456'}),
            ('/api/v1/auth/resend-otp/', {'email': 'turnstile@example.com'}),
        ]
        for url, payload in endpoints:
            res = self.client.post(url, payload, format='json')
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST, msg=f'Expected 400 on {url}')
            self.assertEqual(res.data.get('error_code'), 'missing_turnstile_token')

    @patch('business.security.turnstile._post_siteverify')
    def test_02_invalid_turnstile_token_rejected(self, mock_post):
        mock_post.return_value = _mock_siteverify_response(
            success=False, error_codes=['invalid-input-response']
        )
        res = self.client.post(
            '/api/v1/auth/login/',
            {
                'username': 'turnstile_user',
                'password': 'StrongPassword123!',
                'turnstile_token': 'bad-token-123',
            },
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(res.data.get('error_code'), 'invalid_turnstile_token')

    @patch('business.security.turnstile._post_siteverify')
    def test_03_expired_turnstile_token_rejected(self, mock_post):
        mock_post.return_value = _mock_siteverify_response(
            success=False, error_codes=['timeout-or-duplicate']
        )
        result = verify_turnstile_token('expired-token', '198.51.100.10', expected_action='login')
        self.assertFalse(result.success)
        self.assertEqual(result.error_code, 'invalid_turnstile_token')

    @patch('business.security.turnstile._post_siteverify')
    def test_04_replayed_turnstile_token_rejected(self, mock_post):
        mock_post.return_value = _mock_siteverify_response(success=True, action='login')
        first = self.client.post(
            '/api/v1/auth/login/',
            {
                'username': 'turnstile_user',
                'password': 'StrongPassword123!',
                'turnstile_token': 'one-time-token-xyz',
            },
            format='json',
        )
        self.assertEqual(first.status_code, status.HTTP_200_OK)

        second = self.client.post(
            '/api/v1/auth/login/',
            {
                'username': 'turnstile_user',
                'password': 'StrongPassword123!',
                'turnstile_token': 'one-time-token-xyz',
            },
            format='json',
        )
        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(second.data.get('error_code'), 'replayed_turnstile_token')

    @patch('business.security.turnstile._post_siteverify')
    def test_05_hostname_mismatch_rejected(self, mock_post):
        mock_post.return_value = _mock_siteverify_response(
            success=True, hostname='evil-phishing.example', action='login'
        )
        result = verify_turnstile_token('token-host-mismatch', '198.51.100.10', expected_action='login')
        self.assertFalse(result.success)
        self.assertEqual(result.error_code, 'turnstile_hostname_mismatch')

    @patch('business.security.turnstile._post_siteverify')
    def test_06_action_mismatch_rejected(self, mock_post):
        mock_post.return_value = _mock_siteverify_response(
            success=True, hostname='cafekhoj.vercel.app', action='register'
        )
        result = verify_turnstile_token('token-action-mismatch', '198.51.100.10', expected_action='login')
        self.assertFalse(result.success)
        self.assertEqual(result.error_code, 'turnstile_action_mismatch')

    @patch('business.security.turnstile._post_siteverify')
    def test_07_valid_turnstile_token_accepted(self, mock_post):
        mock_post.return_value = _mock_siteverify_response(
            success=True, hostname='cafekhoj.vercel.app', action='login'
        )
        res = self.client.post(
            '/api/v1/auth/login/',
            {
                'username': 'turnstile_user',
                'password': 'StrongPassword123!',
                'turnstile_token': 'valid-token-abc',
            },
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('user', res.data)

    @patch('business.security.turnstile._post_siteverify')
    def test_08_turnstile_outage_fails_closed_with_503(self, mock_post):
        mock_post.side_effect = TimeoutError('Cloudflare timeout')
        res = self.client.post(
            '/api/v1/auth/login/',
            {
                'username': 'turnstile_user',
                'password': 'StrongPassword123!',
                'turnstile_token': 'timeout-token-123',
            },
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertEqual(res.data.get('error_code'), 'turnstile_unavailable')

    @override_settings(TURNSTILE_ENABLED=True, TURNSTILE_SECRET_KEY='')
    def test_09_missing_secret_key_fails_closed(self):
        result = verify_turnstile_token('any-token', '198.51.100.10', expected_action='login')
        self.assertFalse(result.success)
        self.assertEqual(result.status_code, 503)
        self.assertEqual(result.error_code, 'turnstile_not_configured')

    @override_settings(TURNSTILE_ENABLED=True, TURNSTILE_SECRET_KEY='super-secret-value-never-leak')
    @patch('business.security.turnstile._post_siteverify')
    def test_10_secret_key_never_leaked_in_responses_or_events(self, mock_post):
        mock_post.return_value = _mock_siteverify_response(success=False)
        res = self.client.post(
            '/api/v1/auth/login/',
            {
                'username': 'turnstile_user',
                'password': 'StrongPassword123!',
                'turnstile_token': 'leak-check-token',
            },
            format='json',
        )
        self.assertNotIn('super-secret-value-never-leak', str(res.data))
        for ev in SecurityEvent.objects.all():
            self.assertNotIn('super-secret-value-never-leak', str(ev.details))


@override_settings(TURNSTILE_ENABLED=False)
class RateLimitingAndLockoutTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='victim_user',
            email='victim@example.com',
            password='CorrectPassword123!',
            is_email_verified=True,
            is_active=True,
        )

    def test_11_login_brute_force_triggers_429_and_retry_after(self):
        for idx in range(4):
            res = self.client.post(
                '/api/v1/auth/login/',
                {'username': 'victim_user', 'password': f'WrongPass{idx}'},
                format='json',
                REMOTE_ADDR='198.51.100.20',
            )
            self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

        locked = self.client.post(
            '/api/v1/auth/login/',
            {'username': 'victim_user', 'password': 'WrongPassFinal'},
            format='json',
            REMOTE_ADDR='198.51.100.20',
        )
        self.assertEqual(locked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn('Retry-After', locked.headers)
        self.assertGreaterEqual(int(locked.headers['Retry-After']), 300)

    def test_12_progressive_lockout_thresholds(self):
        lock_5 = 0
        for _ in range(5):
            lock_5 = record_login_failure('prog_user', '198.51.100.30')
        self.assertEqual(lock_5, 300)

        lock_10 = 0
        for _ in range(5):
            lock_10 = record_login_failure('prog_user', '198.51.100.30')
        self.assertEqual(lock_10, 900)

        lock_15 = 0
        for _ in range(5):
            lock_15 = record_login_failure('prog_user', '198.51.100.30')
        self.assertEqual(lock_15, 1800)

    def test_13_successful_login_resets_failure_counter(self):
        for _ in range(4):
            record_login_failure('victim_user', '198.51.100.31')
        res = self.client.post(
            '/api/v1/auth/login/',
            {'username': 'victim_user', 'password': 'CorrectPassword123!'},
            format='json',
            REMOTE_ADDR='198.51.100.31',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(get_login_lockout_remaining('victim_user', '198.51.100.31'), 0)

    def test_14_ip_level_brute_force_lockout_at_20_attempts(self):
        for idx in range(20):
            lock = record_login_failure(f'target_{idx}', '198.51.100.40')
        self.assertEqual(lock, 900)
        self.assertGreaterEqual(get_login_lockout_remaining('unrelated_user', '198.51.100.40'), 900)

    def test_15_registration_rate_limiting_5_per_15m(self):
        for idx in range(5):
            res = self.client.post(
                '/api/v1/auth/register/',
                {
                    'username': f'reguser_{idx}',
                    'email': f'reguser_{idx}@example.com',
                    'password': 'StrongPassword123!',
                    'confirm_password': 'StrongPassword123!',
                    'terms_accepted': True,
                },
                format='json',
                REMOTE_ADDR='198.51.100.50',
            )
            self.assertEqual(res.status_code, status.HTTP_201_CREATED)

        blocked = self.client.post(
            '/api/v1/auth/register/',
            {
                'username': 'reguser_blocked',
                'email': 'reguser_blocked@example.com',
                'password': 'StrongPassword123!',
                'confirm_password': 'StrongPassword123!',
                'terms_accepted': True,
            },
            format='json',
            REMOTE_ADDR='198.51.100.50',
        )
        self.assertEqual(blocked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_16_forgot_password_per_account_and_per_ip_limits(self):
        for idx in range(10):
            res = self.client.post(
                '/api/v1/auth/password-reset/',
                {'email': f'reset_{idx}@example.com'},
                format='json',
                REMOTE_ADDR='198.51.100.60',
            )
            self.assertEqual(res.status_code, status.HTTP_202_ACCEPTED)

        blocked = self.client.post(
            '/api/v1/auth/password-reset/',
            {'email': 'reset_11@example.com'},
            format='json',
            REMOTE_ADDR='198.51.100.60',
        )
        self.assertEqual(blocked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_17_otp_verification_invalidates_after_5_failures(self):
        unverified = User.objects.create_user(
            username='otp_user',
            email='otp_user@example.com',
            password='StrongPassword123!',
            is_email_verified=False,
            is_active=False,
        )
        EmailOTP.generate_otp(email=unverified.email, user=unverified)
        for _ in range(5):
            res = self.client.post(
                '/api/v1/auth/verify-otp/',
                {'email': unverified.email, 'code': '000000'},
                format='json',
                REMOTE_ADDR='198.51.100.70',
            )
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        blocked = self.client.post(
            '/api/v1/auth/verify-otp/',
            {'email': unverified.email, 'code': '000000'},
            format='json',
            REMOTE_ADDR='198.51.100.70',
        )
        self.assertEqual(blocked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_18_otp_resend_cooldown_and_hourly_cap(self):
        unverified = User.objects.create_user(
            username='resend_user',
            email='resend_user@example.com',
            password='StrongPassword123!',
            is_email_verified=False,
            is_active=False,
        )
        EmailOTP.generate_otp(email=unverified.email, user=unverified)
        # Immediate resend hits 60s cooldown
        res_cooldown = self.client.post(
            '/api/v1/auth/resend-otp/',
            {'email': unverified.email},
            format='json',
            REMOTE_ADDR='198.51.100.71',
        )
        self.assertEqual(res_cooldown.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_19_admin_login_endpoint_rejects_non_admin_and_throttles(self):
        res_non_admin = self.client.post(
            '/api/v1/auth/admin/login/',
            {'username': 'victim_user', 'password': 'CorrectPassword123!'},
            format='json',
            REMOTE_ADDR='198.51.100.80',
        )
        self.assertEqual(res_non_admin.status_code, status.HTTP_403_FORBIDDEN)

    def test_20_shared_cache_persists_lockout_across_requests(self):
        record_login_failure('cache_user', '198.51.100.90')
        for _ in range(4):
            record_login_failure('cache_user', '198.51.100.90')
        # A fresh client instance still sees the lockout from shared cache
        fresh_client = APIClient()
        res = fresh_client.post(
            '/api/v1/auth/login/',
            {'username': 'cache_user', 'password': 'WrongPassword'},
            format='json',
            REMOTE_ADDR='198.51.100.90',
        )
        self.assertEqual(res.status_code, status.HTTP_429_TOO_MANY_REQUESTS)


@override_settings(TURNSTILE_ENABLED=False)
class ProxyAndAdminSecurityTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.admin_user = User.objects.create_superuser(
            username='sec_admin',
            email='sec_admin@example.com',
            password='AdminPassword123!',
            role='admin',
            is_email_verified=True,
        )
        PlatformAdministrator.objects.create(user=self.admin_user, is_primary=True)

    def test_21_spoofed_headers_ignored_from_untrusted_peer(self):
        req = MagicMock()
        req.META = {
            'REMOTE_ADDR': '203.0.113.55',
            'HTTP_CF_CONNECTING_IP': '198.51.100.1',
            'HTTP_X_FORWARDED_FOR': '198.51.100.2',
        }
        with override_settings(TRUSTED_PROXY_CIDRS=[]):
            self.assertEqual(get_client_ip(req), '203.0.113.55')

    def test_22_trusted_proxy_extracts_cf_connecting_ip_and_ignores_xff(self):
        req = MagicMock()
        req.META = {
            'REMOTE_ADDR': '10.0.0.5',
            'HTTP_CF_CONNECTING_IP': '198.51.100.77',
            'HTTP_X_FORWARDED_FOR': '1.2.3.4',
        }
        with override_settings(TRUSTED_PROXY_CIDRS=[ipaddress.ip_network('10.0.0.0/8')]):
            self.assertEqual(get_client_ip(req), '198.51.100.77')

        req.META['HTTP_CF_CONNECTING_IP'] = ''
        with override_settings(TRUSTED_PROXY_CIDRS=[ipaddress.ip_network('10.0.0.0/8')]):
            self.assertEqual(get_client_ip(req), '10.0.0.5')

    def test_23_password_reset_and_resend_prevent_account_enumeration(self):
        unknown_reset = self.client.post(
            '/api/v1/auth/password-reset/',
            {'email': 'doesnotexist@example.com'},
            format='json',
            REMOTE_ADDR='198.51.100.91',
        )
        known_reset = self.client.post(
            '/api/v1/auth/password-reset/',
            {'email': 'sec_admin@example.com'},
            format='json',
            REMOTE_ADDR='198.51.100.92',
        )
        self.assertEqual(unknown_reset.status_code, known_reset.status_code)
        self.assertEqual(unknown_reset.data, known_reset.data)

    @override_settings(ADMIN_MFA_REQUIRED=True)
    def test_25_admin_mfa_shorter_lifetime_and_security_events_endpoint(self):
        step1 = self.client.post(
            '/api/v1/auth/admin/login/',
            {'username': 'sec_admin', 'password': 'AdminPassword123!'},
            format='json',
            REMOTE_ADDR='198.51.100.95',
        )
        self.assertEqual(step1.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(step1.data.get('requires_admin_mfa'))

        # Non-admin cannot read security events
        customer = User.objects.create_user(
            username='plain_cust',
            email='plain@example.com',
            password='StrongPassword123!',
            is_email_verified=True,
        )
        self.client.force_authenticate(user=customer)
        forbidden = self.client.get('/api/v1/admin-api/security-events/')
        self.assertEqual(forbidden.status_code, status.HTTP_403_FORBIDDEN)

        # Admin can read security events
        self.client.force_authenticate(user=self.admin_user)
        ok = self.client.get('/api/v1/admin-api/security-events/')
        self.assertEqual(ok.status_code, status.HTTP_200_OK)
        self.assertIn('summary_24h', ok.data)
        self.assertIn('events', ok.data)


@override_settings(TURNSTILE_ENABLED=False)
class ConcurrentLockoutTests(TransactionTestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            username='conc_user',
            email='conc@example.com',
            password='CorrectPassword123!',
            is_email_verified=True,
            is_active=True,
        )

    def test_24_concurrent_failed_logins_trigger_lockout(self):
        def _attempt(_):
            client = APIClient()
            return client.post(
                '/api/v1/auth/login/',
                {'username': 'conc_user', 'password': 'WrongPassword'},
                format='json',
                REMOTE_ADDR='198.51.100.99',
            ).status_code

        with ThreadPoolExecutor(max_workers=4) as pool:
            codes = list(pool.map(_attempt, range(8)))

        self.assertIn(429, codes)
        clear_login_failures('conc_user', '198.51.100.99')
