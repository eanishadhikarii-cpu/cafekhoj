"""
Automated unit and distributed multi-process tests for RedisAtomicRateLimiter
and CafeKhojScopedRateThrottle.

Unit tests run in all environments. Real-Redis integration and multi-worker
process concurrency tests run when TEST_REDIS_URL is set (e.g. GitHub Actions
``redis-throttle-tests`` job with an isolated ``redis:7-alpine`` service).
"""

import concurrent.futures
import multiprocessing
import os
import time
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.test import RequestFactory, TestCase, override_settings
from rest_framework.exceptions import Throttled

from core.throttling import (
    CafeKhojScopedRateThrottle,
    NON_SENSITIVE_THROTTLE_SCOPES,
    RedisAtomicRateLimiter,
    SENSITIVE_THROTTLE_SCOPES,
    parse_rate_string,
    reset_redis_rate_limiter,
)

TEST_REDIS_URL = os.getenv('TEST_REDIS_URL', '').strip()


def _worker_process_hit(
    worker_id: int,
    redis_url: str,
    prefix: str,
    scope: str,
    rules: list[tuple[int, int]],
    barrier,
    result_queue,
) -> None:
    """Executed in an independent OS process to simulate separate Django workers."""
    limiter = RedisAtomicRateLimiter(redis_url=redis_url, key_prefix=prefix)
    try:
        barrier.wait(timeout=15)
        result = limiter.check(scope=scope, ident='shared-client-ip', rules=rules)
        result_queue.put((worker_id, result.allowed, result.retry_after_seconds, None))
    except Exception as exc:  # pragma: no cover - surfaced by parent assertion
        result_queue.put((worker_id, False, 0.0, f'{exc.__class__.__name__}: {exc}'))
    finally:
        limiter.close()


class RateLimiterUnitTests(TestCase):
    """Fast, Redis-independent checks for rate-limiter logic and fail-closed policy."""

    def tearDown(self):
        reset_redis_rate_limiter()

    def test_parse_rate_string_supports_standard_and_multi_unit(self):
        self.assertEqual(parse_rate_string('5/min'), (5, 60))
        self.assertEqual(parse_rate_string('5/5m'), (5, 300))
        self.assertEqual(parse_rate_string('3/15m'), (3, 900))
        self.assertEqual(parse_rate_string('10/30s'), (10, 30))
        self.assertEqual(parse_rate_string('20/h'), (20, 3600))
        self.assertEqual(parse_rate_string('2/d'), (2, 86400))
        self.assertEqual(parse_rate_string('invalid'), (None, None))
        self.assertEqual(parse_rate_string(None), (None, None))

    def test_key_ident_uses_user_when_authenticated_and_ip_otherwise(self):
        rf = RequestFactory()
        throttle = CafeKhojScopedRateThrottle()

        anon_req = rf.get('/')
        anon_req.META['REMOTE_ADDR'] = '198.51.100.10'
        anon_req.user = SimpleNamespace(is_authenticated=False, pk=None)
        self.assertEqual(throttle.get_rate_limit_key_ident(anon_req), 'ip:198.51.100.10')

        auth_req = rf.get('/')
        auth_req.META['REMOTE_ADDR'] = '198.51.100.10'
        auth_req.user = SimpleNamespace(is_authenticated=True, pk=42)
        self.assertEqual(throttle.get_rate_limit_key_ident(auth_req), 'user:42')

    def test_burst_and_sustained_rules_combined(self):
        throttle = CafeKhojScopedRateThrottle()
        throttle.scope = 'login'
        with override_settings(THROTTLE_BURST_RATES={'login': '2/5s'}):
            rules = throttle.get_rate_rules('login')
        self.assertEqual(rules, [(2, 5), (5, 60)])

    def test_hash_tag_is_bounded_and_cluster_safe(self):
        limiter = RedisAtomicRateLimiter(redis_url='redis://127.0.0.1:6379/15')
        try:
            short_tag = limiter._build_hash_tag('login', '198.51.100.1')
            long_ident = 'a' * 500 + '@evil\r\ninjected'
            long_tag = limiter._build_hash_tag('login', long_ident)
            self.assertEqual(short_tag, 'login:198.51.100.1')
            self.assertLess(len(long_tag), 90)
            self.assertNotIn('\r', long_tag)
            self.assertNotIn('\n', long_tag)
        finally:
            limiter.close()

    def test_sensitive_scopes_fail_closed_even_if_non_sensitive_fail_open_enabled(self):
        rf = RequestFactory()
        req = rf.post('/api/v1/auth/login/')
        req.META['REMOTE_ADDR'] = '198.51.100.55'
        mock_limiter = MagicMock()
        mock_limiter.check.side_effect = ConnectionError('Redis unreachable')

        with override_settings(THROTTLE_FAIL_OPEN_NON_SENSITIVE=True, THROTTLE_FAIL_CLOSED_WAIT_SECONDS=45):
            with patch('core.throttling.get_redis_rate_limiter', return_value=mock_limiter):
                for scope in SENSITIVE_THROTTLE_SCOPES:
                    throttle = CafeKhojScopedRateThrottle()
                    view = SimpleNamespace(throttle_scope=scope)
                    with self.assertRaises(Throttled) as ctx:
                        throttle.allow_request(req, view)
                    self.assertEqual(ctx.exception.wait, 45)

    def test_non_sensitive_scopes_fail_closed_by_default_and_respect_opt_in(self):
        rf = RequestFactory()
        req = rf.get('/api/v1/cafes/')
        req.META['REMOTE_ADDR'] = '198.51.100.56'
        mock_limiter = MagicMock()
        mock_limiter.check.side_effect = ConnectionError('Redis unreachable')

        with patch('core.throttling.get_redis_rate_limiter', return_value=mock_limiter):
            # Default: fail closed
            with override_settings(THROTTLE_FAIL_OPEN_NON_SENSITIVE=False):
                for scope in NON_SENSITIVE_THROTTLE_SCOPES:
                    throttle = CafeKhojScopedRateThrottle()
                    view = SimpleNamespace(throttle_scope=scope)
                    with self.assertRaises(Throttled):
                        throttle.allow_request(req, view)

            # Explicit opt-in: fail open only for non-sensitive scopes
            with override_settings(THROTTLE_FAIL_OPEN_NON_SENSITIVE=True):
                for scope in NON_SENSITIVE_THROTTLE_SCOPES:
                    throttle = CafeKhojScopedRateThrottle()
                    view = SimpleNamespace(throttle_scope=scope)
                    self.assertTrue(throttle.allow_request(req, view))

    def test_retry_after_wait_uses_redis_result(self):
        rf = RequestFactory()
        req = rf.post('/api/v1/auth/login/')
        req.META['REMOTE_ADDR'] = '198.51.100.77'
        mock_result = SimpleNamespace(allowed=False, retry_after_seconds=12.2, remaining=0)
        mock_limiter = MagicMock()
        mock_limiter.check.return_value = mock_result

        throttle = CafeKhojScopedRateThrottle()
        view = SimpleNamespace(throttle_scope='login')
        with patch('core.throttling.get_redis_rate_limiter', return_value=mock_limiter):
            self.assertFalse(throttle.allow_request(req, view))
        self.assertEqual(throttle.wait(), 13)

    def test_reconnect_after_transient_error(self):
        rf = RequestFactory()
        req = rf.post('/api/v1/auth/login/')
        req.META['REMOTE_ADDR'] = '198.51.100.88'
        mock_limiter = MagicMock()
        mock_limiter.check.side_effect = [
            ConnectionError('transient drop'),
            SimpleNamespace(allowed=True, retry_after_seconds=0.0, remaining=4),
        ]

        throttle = CafeKhojScopedRateThrottle()
        view = SimpleNamespace(throttle_scope='login')
        with patch('core.throttling.get_redis_rate_limiter', return_value=mock_limiter):
            with self.assertRaises(Throttled):
                throttle.allow_request(req, view)
            self.assertTrue(throttle.allow_request(req, view))


@unittest.skipUnless(TEST_REDIS_URL, 'TEST_REDIS_URL not configured; skipping real-Redis integration tests.')
class RedisAtomicRateLimiterIntegrationTests(TestCase):
    """
    Real-Redis verification suite covering sequential, threaded, multi-process,
    burst/sustained, expiration, isolation, outage, reconnect, and Retry-After.
    """

    def setUp(self):
        import redis

        self.prefix = f'cafekhoj:test:{os.getpid()}:{time.time_ns()}'
        self.redis_client = redis.Redis.from_url(TEST_REDIS_URL, decode_responses=True)
        self.redis_client.ping()
        self.limiter = RedisAtomicRateLimiter(redis_url=TEST_REDIS_URL, key_prefix=self.prefix)

    def tearDown(self):
        self.limiter.close()
        keys = list(self.redis_client.scan_iter(match=f'{self.prefix}:*'))
        if keys:
            self.redis_client.delete(*keys)
        self.redis_client.close()
        reset_redis_rate_limiter()

    def test_01_sequential_limit_and_retry_after(self):
        rules = [(5, 10)]
        for i in range(5):
            res = self.limiter.check('login', 'ip:203.0.113.1', rules)
            self.assertTrue(res.allowed, f'request {i + 1} should be allowed')
            self.assertEqual(res.remaining, 4 - i)
            self.assertEqual(res.retry_after_seconds, 0.0)

        denied = self.limiter.check('login', 'ip:203.0.113.1', rules)
        self.assertFalse(denied.allowed)
        self.assertGreater(denied.retry_after_seconds, 0.0)
        self.assertLessEqual(denied.retry_after_seconds, 10.1)
        self.assertEqual(denied.remaining, 0)

    def test_02_concurrent_threads_exact_limit(self):
        rules = [(5, 30)]
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
            results = list(pool.map(lambda _: self.limiter.check('login', 'ip:203.0.113.2', rules), range(10)))
        accepted = sum(1 for r in results if r.allowed)
        rejected = sum(1 for r in results if not r.allowed)
        self.assertEqual(accepted, 5)
        self.assertEqual(rejected, 5)

    def test_03_multi_process_independent_workers_exact_limit(self):
        """10 independent OS worker processes hit the same key simultaneously at limit=5."""
        ctx = multiprocessing.get_context('spawn')
        barrier = ctx.Barrier(10)
        result_queue = ctx.Queue()
        rules = [(5, 30)]
        procs = [
            ctx.Process(
                target=_worker_process_hit,
                args=(i, TEST_REDIS_URL, self.prefix, 'login', rules, barrier, result_queue),
            )
            for i in range(10)
        ]
        for proc in procs:
            proc.start()
        for proc in procs:
            proc.join(timeout=20)
            self.assertEqual(proc.exitcode, 0, f'worker process exited with {proc.exitcode}')

        outcomes = [result_queue.get(timeout=5) for _ in range(10)]
        errors = [err for _, _, _, err in outcomes if err is not None]
        self.assertEqual(errors, [], f'worker errors: {errors}')

        accepted = sum(1 for _, allowed, _, _ in outcomes if allowed)
        rejected = sum(1 for _, allowed, _, _ in outcomes if not allowed)
        rejected_retries = [retry for _, allowed, retry, _ in outcomes if not allowed]
        version = self.redis_client.info('server').get('redis_version')
        print(
            f'\n[MULTI-WORKER EVIDENCE] redis_version={version} workers=10 '
            f'requests=10 limit=5 accepted={accepted} rejected={rejected} '
            f'retry_after_sample={rejected_retries[:3]}'
        )
        self.assertEqual(accepted, 5)
        self.assertEqual(rejected, 5)
        for retry in rejected_retries:
            self.assertGreater(retry, 0.0)

    def test_04_shared_state_across_independent_limiter_instances(self):
        other = RedisAtomicRateLimiter(redis_url=TEST_REDIS_URL, key_prefix=self.prefix)
        try:
            rules = [(3, 30)]
            self.assertTrue(self.limiter.check('login', 'ip:203.0.113.4', rules).allowed)
            self.assertTrue(other.check('login', 'ip:203.0.113.4', rules).allowed)
            self.assertTrue(self.limiter.check('login', 'ip:203.0.113.4', rules).allowed)
            self.assertFalse(other.check('login', 'ip:203.0.113.4', rules).allowed)
        finally:
            other.close()

    def test_05_different_users_and_ips_are_isolated(self):
        rules = [(2, 30)]
        for ident in ('user:1', 'user:2', 'ip:198.51.100.1', 'ip:198.51.100.2'):
            self.assertTrue(self.limiter.check('upload', ident, rules).allowed)
            self.assertTrue(self.limiter.check('upload', ident, rules).allowed)
            self.assertFalse(self.limiter.check('upload', ident, rules).allowed)

    def test_06_expiration_and_window_reset(self):
        rules = [(2, 1)]
        self.assertTrue(self.limiter.check('login', 'ip:203.0.113.6', rules).allowed)
        self.assertTrue(self.limiter.check('login', 'ip:203.0.113.6', rules).allowed)
        self.assertFalse(self.limiter.check('login', 'ip:203.0.113.6', rules).allowed)
        time.sleep(1.15)
        self.assertTrue(self.limiter.check('login', 'ip:203.0.113.6', rules).allowed)

    def test_07_burst_and_sustained_limits_atomic(self):
        # Burst: 2 per 1s, Sustained: 3 per 10s
        rules = [(2, 1), (3, 10)]
        self.assertTrue(self.limiter.check('login', 'ip:203.0.113.7', rules).allowed)
        self.assertTrue(self.limiter.check('login', 'ip:203.0.113.7', rules).allowed)
        # Blocked by burst (2/1s)
        burst_blocked = self.limiter.check('login', 'ip:203.0.113.7', rules)
        self.assertFalse(burst_blocked.allowed)
        time.sleep(1.15)
        # Burst reset; 3rd request allowed under sustained (3/10s)
        self.assertTrue(self.limiter.check('login', 'ip:203.0.113.7', rules).allowed)
        # 4th request blocked by sustained (3/10s) even though burst has room
        sustained_blocked = self.limiter.check('login', 'ip:203.0.113.7', rules)
        self.assertFalse(sustained_blocked.allowed)
        self.assertGreater(sustained_blocked.retry_after_seconds, 1.0)

    def test_08_bounded_key_growth_ttls_always_set(self):
        rules = [(3, 5)]
        self.limiter.check('login', 'ip:203.0.113.8', rules)
        keys = list(self.redis_client.scan_iter(match=f'{self.prefix}:*'))
        self.assertGreaterEqual(len(keys), 2)
        for key in keys:
            ttl = self.redis_client.pttl(key)
            self.assertGreater(ttl, 0, f'key {key} must have bounded TTL')

    def test_09_outage_fails_closed_and_recovers(self):
        rf = RequestFactory()
        req = rf.post('/api/v1/auth/login/')
        req.META['REMOTE_ADDR'] = '203.0.113.9'
        view = SimpleNamespace(throttle_scope='login')

        # Unreachable Redis port -> fail-closed 429
        with override_settings(
            RATE_LIMIT_REDIS_URL='redis://127.0.0.1:6399/0',
            REDIS_SOCKET_CONNECT_TIMEOUT=0.2,
            REDIS_SOCKET_TIMEOUT=0.2,
        ):
            throttle = CafeKhojScopedRateThrottle()
            with self.assertRaises(Throttled):
                throttle.allow_request(req, view)

        # Point back to live Redis -> recovers immediately
        with override_settings(
            RATE_LIMIT_REDIS_URL=TEST_REDIS_URL,
            RATE_LIMIT_KEY_PREFIX=self.prefix,
        ):
            throttle = CafeKhojScopedRateThrottle()
            self.assertTrue(throttle.allow_request(req, view))

    def test_10_all_or_nothing_multi_rule_does_not_consume_other_rule(self):
        # Burst: 1 per 1s, Sustained: 2 per 10s
        rules = [(1, 1), (2, 10)]
        ident = 'ip:203.0.113.10'
        self.assertTrue(self.limiter.check('login', ident, rules).allowed)
        # Denied by burst (1/1s); must NOT consume the 2nd sustained slot
        self.assertFalse(self.limiter.check('login', ident, rules).allowed)
        time.sleep(1.15)
        # Sustained should still have 1 slot remaining
        self.assertTrue(self.limiter.check('login', ident, rules).allowed)
        # Now sustained is exhausted
        self.assertFalse(self.limiter.check('login', ident, rules).allowed)
