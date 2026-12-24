import logging
import re
from django.core.cache import cache, caches
from rest_framework.throttling import ScopedRateThrottle

logger = logging.getLogger(__name__)

_RATE_PATTERN = re.compile(r'^(?P<num>\d+)/(?P<mult>\d*)(?P<unit>[smhd])', re.IGNORECASE)


def _safe_cache_get(key: str, default=None):
    try:
        return cache.get(key, default)
    except Exception as exc:
        logger.error('Primary cache get failed (%s); falling back to safe default.', exc.__class__.__name__)
        return default


def _safe_cache_set(key: str, value, timeout: int) -> None:
    try:
        cache.set(key, value, timeout=timeout)
    except Exception as exc:
        logger.error('Primary cache set failed (%s); continuing degraded.', exc.__class__.__name__)


def _safe_cache_delete(key: str) -> None:
    try:
        cache.delete(key)
    except Exception as exc:
        logger.error('Primary cache delete failed (%s).', exc.__class__.__name__)


class CafeKhojScopedRateThrottle(ScopedRateThrottle):
    """
    ScopedRateThrottle supporting multi-unit durations such as '5/5m', '3/15m',
    as well as standard DRF rates ('5/min', '5/hour'), with resilient handling
    if a remote Redis cache is temporarily unreachable.
    """

    def parse_rate(self, rate):
        if rate is None:
            return (None, None)
        match = _RATE_PATTERN.match(rate.strip())
        if not match:
            return super().parse_rate(rate)
        num_requests = int(match.group('num'))
        multiplier = int(match.group('mult') or 1)
        unit = match.group('unit').lower()
        unit_seconds = {'s': 1, 'm': 60, 'h': 3600, 'd': 86400}[unit]
        return (num_requests, multiplier * unit_seconds)

    def allow_request(self, request, view):
        try:
            return super().allow_request(request, view)
        except Exception as exc:
            logger.error('Rate throttle cache error (%s); allowing request in degraded mode.', exc.__class__.__name__)
            return True


def _normalize_key_part(value: str) -> str:
    return re.sub(r'[^a-zA-Z0-9_.:-]', '_', (value or '').strip().lower())[:120]


def get_login_lockout_remaining(username: str, ip_address: str) -> int:
    """
    Returns remaining lockout seconds if the (username, ip) pair or account
    is temporarily locked out after repeated failed logins, else 0.
    """
    norm_user = _normalize_key_part(username)
    norm_ip = _normalize_key_part(ip_address or 'unknown')

    ip_lock_key = f'cafekhoj:login_lock:{norm_user}:{norm_ip}'
    acct_lock_key = f'cafekhoj:login_acct_lock:{norm_user}'

    ip_ttl = _safe_cache_get(ip_lock_key)
    acct_ttl = _safe_cache_get(acct_lock_key)
    if ip_ttl:
        return int(ip_ttl)
    if acct_ttl:
        return int(acct_ttl)
    return 0


def record_login_failure(username: str, ip_address: str) -> int:
    """
    Records a failed login attempt and applies progressive temporary lockouts.
    Returns lockout duration in seconds if triggered, else 0.
    """
    norm_user = _normalize_key_part(username)
    norm_ip = _normalize_key_part(ip_address or 'unknown')

    fail_key = f'cafekhoj:login_fail:{norm_user}:{norm_ip}'
    acct_fail_key = f'cafekhoj:login_acct_fail:{norm_user}'

    ip_count = (_safe_cache_get(fail_key) or 0) + 1
    _safe_cache_set(fail_key, ip_count, timeout=900)

    acct_count = (_safe_cache_get(acct_fail_key) or 0) + 1
    _safe_cache_set(acct_fail_key, acct_count, timeout=900)

    lock_seconds = 0
    if ip_count >= 10:
        lock_seconds = 900
    elif ip_count >= 8:
        lock_seconds = 300
    elif ip_count >= 5:
        lock_seconds = 60

    if lock_seconds:
        _safe_cache_set(f'cafekhoj:login_lock:{norm_user}:{norm_ip}', lock_seconds, timeout=lock_seconds)
        logger.warning(
            'Progressive login lockout triggered for account=%s ip=%s failures=%s duration=%ss',
            norm_user,
            norm_ip,
            ip_count,
            lock_seconds,
        )

    # High-threshold distributed brute-force protection without permanent lockout
    if acct_count >= 15:
        acct_lock_seconds = 300
        _safe_cache_set(f'cafekhoj:login_acct_lock:{norm_user}', acct_lock_seconds, timeout=acct_lock_seconds)
        logger.warning(
            'Distributed account-level temporary lockout triggered for account=%s failures=%s',
            norm_user,
            acct_count,
        )
        lock_seconds = max(lock_seconds, acct_lock_seconds)

    return lock_seconds


def clear_login_failures(username: str, ip_address: str) -> None:
    norm_user = _normalize_key_part(username)
    norm_ip = _normalize_key_part(ip_address or 'unknown')
    _safe_cache_delete(f'cafekhoj:login_fail:{norm_user}:{norm_ip}')
    _safe_cache_delete(f'cafekhoj:login_lock:{norm_user}:{norm_ip}')
    _safe_cache_delete(f'cafekhoj:login_acct_fail:{norm_user}')
    _safe_cache_delete(f'cafekhoj:login_acct_lock:{norm_user}')
