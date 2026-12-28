from dataclasses import dataclass
import hashlib
import ipaddress
import logging
import math
import re
import threading
from typing import Optional

from django.conf import settings
from django.core.cache import cache, caches
from rest_framework.exceptions import Throttled
from rest_framework.throttling import ScopedRateThrottle

try:
    import redis
    from redis.exceptions import RedisError
except ImportError:  # pragma: no cover - redis is listed in requirements.txt
    redis = None  # type: ignore[assignment]
    RedisError = Exception  # type: ignore[assignment,misc]

logger = logging.getLogger(__name__)

_RATE_PATTERN = re.compile(r'^(?P<num>\d+)/(?P<mult>\d*)(?P<unit>[smhd])', re.IGNORECASE)

# Explicit sensitivity classification for fail-closed policy on Redis outages.
# Sensitive scopes ALWAYS fail closed with HTTP 429 when shared rate-limit
# storage is unavailable. Non-sensitive scopes also fail closed by default,
# unless THROTTLE_FAIL_OPEN_NON_SENSITIVE is explicitly enabled in settings.
SENSITIVE_THROTTLE_SCOPES = frozenset({
    'login',
    'admin_login',
    'register',
    'otp_verify',
    'otp_resend',
    'password_reset_request',
    'password_reset_confirm',
    'public_inquiry',
    'token_refresh',
    'upload',
    'review_create',
})
NON_SENSITIVE_THROTTLE_SCOPES = frozenset({
    'analytics',
    'search',
    'helpful',
})

# Atomic multi-rule sliding-window log rate limiter executed inside Redis.
# Uses Redis server-side TIME so worker clock skew cannot distort windows.
# Checks ALL rules (e.g. burst + sustained) before recording the request, so a
# request denied by one rule never consumes quota in another rule.
#
# KEYS[1]: sequence key (same hash tag as rule keys for Redis Cluster safety)
# KEYS[2..N]: sorted-set keys, one per rate rule
# ARGV: pairs of (limit, window_ms) matching KEYS[2..N]
# Returns: {allowed (1|0), retry_after_ms (int), min_remaining (int)}
SLIDING_WINDOW_LUA_SCRIPT = """
local t = redis.call('TIME')
local now_ms = (tonumber(t[1]) * 1000) + math.floor(tonumber(t[2]) / 1000)
local seq_key = KEYS[1]
local num_rules = #KEYS - 1

local max_retry_ms = 0
local min_remaining = -1

for i = 1, num_rules do
    local key = KEYS[i + 1]
    local limit = tonumber(ARGV[(i - 1) * 2 + 1])
    local window_ms = tonumber(ARGV[(i - 1) * 2 + 2])
    local cutoff = now_ms - window_ms

    redis.call('ZREMRANGEBYSCORE', key, '-inf', cutoff)
    local count = redis.call('ZCARD', key)

    if count >= limit then
        local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
        local retry_ms = window_ms
        if #oldest >= 2 then
            retry_ms = math.max(1, (tonumber(oldest[2]) + window_ms) - now_ms)
        end
        if retry_ms > max_retry_ms then
            max_retry_ms = retry_ms
        end
        min_remaining = 0
    else
        local rem = limit - count - 1
        if min_remaining == -1 or rem < min_remaining then
            min_remaining = rem
        end
    end
end

if max_retry_ms > 0 then
    return {0, max_retry_ms, 0}
end

local seq = redis.call('INCR', seq_key)
local member = tostring(now_ms) .. ':' .. tostring(seq)
local max_window_ms = 0

for i = 1, num_rules do
    local key = KEYS[i + 1]
    local window_ms = tonumber(ARGV[(i - 1) * 2 + 2])
    redis.call('ZADD', key, now_ms, member)
    redis.call('PEXPIRE', key, window_ms + 1000)
    if window_ms > max_window_ms then
        max_window_ms = window_ms
    end
end

redis.call('PEXPIRE', seq_key, math.max(max_window_ms + 1000, 60000))
return {1, 0, math.max(0, min_remaining)}
"""

# Atomic INCR + EXPIRE for login failure counters (prevents lost increments).
LOGIN_FAIL_INCR_LUA_SCRIPT = """
local count = redis.call('INCR', KEYS[1])
local ttl = tonumber(ARGV[1])
redis.call('EXPIRE', KEYS[1], ttl)
return count
"""


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    retry_after_seconds: float
    remaining: int


def parse_rate_string(rate: Optional[str]) -> tuple[Optional[int], Optional[int]]:
    """Parse DRF-style and multi-unit rates such as '5/min', '5/5m', '3/15m', '10/30s'."""
    if rate is None:
        return (None, None)
    match = _RATE_PATTERN.match(rate.strip())
    if not match:
        return (None, None)
    num_requests = int(match.group('num'))
    multiplier = int(match.group('mult') or 1)
    unit = match.group('unit').lower()
    unit_seconds = {'s': 1, 'm': 60, 'h': 3600, 'd': 86400}[unit]
    return (num_requests, multiplier * unit_seconds)


class RedisAtomicRateLimiter:
    """
    Production-grade Redis-backed atomic sliding-window rate limiter.

    Guarantees:
    - Single-round-trip atomic check-and-record via Redis Lua (EVALSHA with
      automatic EVAL fallback on NOSCRIPT after Redis restart).
    - Redis server-side TIME eliminates cross-worker clock skew.
    - All-or-nothing evaluation across burst + sustained rules.
    - Bounded key growth via ZREMRANGEBYSCORE and PEXPIRE on every key.
    - Redis Cluster safe keys via shared hash tag ``{scope:ident}``.
    - Explicit socket connect/read timeouts and safe reconnect on transient errors.
    - No process-local locking for request accounting.
    """

    def __init__(
        self,
        redis_url: str,
        key_prefix: str = 'cafekhoj:rl',
        socket_connect_timeout: float = 2.0,
        socket_timeout: float = 2.0,
        health_check_interval: int = 30,
        max_connections: int = 20,
    ):
        if redis is None:
            raise RuntimeError('The redis Python package is required for RedisAtomicRateLimiter.')
        self.redis_url = redis_url
        # Strip braces so key_prefix can never split the {scope:ident} Cluster hash tag.
        self.key_prefix = key_prefix.replace('{', '').replace('}', '').rstrip(':')
        self._pool = redis.ConnectionPool.from_url(
            redis_url,
            socket_connect_timeout=socket_connect_timeout,
            socket_timeout=socket_timeout,
            health_check_interval=health_check_interval,
            max_connections=max_connections,
            decode_responses=True,
            retry_on_timeout=False,
        )
        self._client = redis.Redis(connection_pool=self._pool)
        self._sliding_script = self._client.register_script(SLIDING_WINDOW_LUA_SCRIPT)
        self._login_incr_script = self._client.register_script(LOGIN_FAIL_INCR_LUA_SCRIPT)

    def _build_hash_tag(self, scope: str, ident: str) -> str:
        safe_scope = _normalize_key_part(scope or 'default')
        raw_ident = (ident or 'unknown').strip().lower()
        safe_ident = _normalize_key_part(raw_ident)
        if len(raw_ident) > 120 or safe_ident != raw_ident:
            digest = hashlib.sha256(raw_ident.encode('utf-8')).hexdigest()[:24]
            safe_ident = f'{safe_ident[:40]}_{digest}'
        return f'{safe_scope}:{safe_ident}'

    def check(self, scope: str, ident: str, rules: list[tuple[int, int]]) -> RateLimitResult:
        """
        Atomically check and record a request against one or more
        ``(limit, window_seconds)`` rules.
        """
        valid_rules = [(int(limit), int(window_s) * 1000) for limit, window_s in rules if limit is not None and window_s]
        if not valid_rules:
            return RateLimitResult(allowed=True, retry_after_seconds=0.0, remaining=0)

        tag = self._build_hash_tag(scope, ident)
        keys = [f'{self.key_prefix}:{{{tag}}}:seq']
        args: list[int] = []
        for idx, (limit, window_ms) in enumerate(valid_rules):
            keys.append(f'{self.key_prefix}:{{{tag}}}:{idx}')
            args.extend([limit, window_ms])

        allowed, retry_after_ms, remaining = self._sliding_script(keys=keys, args=args)
        retry_seconds = round(float(retry_after_ms) / 1000.0, 3) if retry_after_ms else 0.0
        return RateLimitResult(
            allowed=bool(int(allowed)),
            retry_after_seconds=retry_seconds,
            remaining=int(remaining),
        )

    def incr_with_ttl(self, key: str, ttl_seconds: int) -> int:
        return int(self._login_incr_script(keys=[key], args=[int(ttl_seconds)]))

    def close(self) -> None:
        try:
            self._pool.disconnect()
        except Exception:
            pass


_limiter_lock = threading.Lock()
_cached_limiter: Optional[RedisAtomicRateLimiter] = None
_cached_limiter_config: Optional[tuple] = None


def get_redis_rate_limiter() -> Optional[RedisAtomicRateLimiter]:
    """
    Return the process-wide RedisAtomicRateLimiter when REDIS_URL is configured,
    or None when running without Redis (e.g. local SQLite development/tests).
    Recreates the limiter cleanly if settings change (e.g. via override_settings).
    """
    global _cached_limiter, _cached_limiter_config
    redis_url = (getattr(settings, 'RATE_LIMIT_REDIS_URL', '') or getattr(settings, 'REDIS_URL', '') or '').strip()
    if not redis_url or redis is None:
        return None

    # Honor IS_TESTING guard so unit tests never accidentally connect to a
    # developer's .env REDIS_URL unless RATE_LIMIT_REDIS_URL is explicitly set.
    if getattr(settings, 'IS_TESTING', False) and not getattr(settings, 'RATE_LIMIT_REDIS_URL', ''):
        return None

    config = (
        redis_url,
        getattr(settings, 'RATE_LIMIT_KEY_PREFIX', 'cafekhoj:rl'),
        float(getattr(settings, 'REDIS_SOCKET_CONNECT_TIMEOUT', 2.0)),
        float(getattr(settings, 'REDIS_SOCKET_TIMEOUT', 2.0)),
        int(getattr(settings, 'REDIS_HEALTH_CHECK_INTERVAL', 30)),
        int(getattr(settings, 'REDIS_MAX_CONNECTIONS', 20)),
    )
    with _limiter_lock:
        if _cached_limiter is None or _cached_limiter_config != config:
            if _cached_limiter is not None:
                _cached_limiter.close()
            _cached_limiter = RedisAtomicRateLimiter(
                redis_url=config[0],
                key_prefix=config[1],
                socket_connect_timeout=config[2],
                socket_timeout=config[3],
                health_check_interval=config[4],
                max_connections=config[5],
            )
            _cached_limiter_config = config
        return _cached_limiter


def reset_redis_rate_limiter() -> None:
    """Close and discard the cached Redis rate limiter (useful in tests/shutdown)."""
    global _cached_limiter, _cached_limiter_config
    with _limiter_lock:
        if _cached_limiter is not None:
            _cached_limiter.close()
        _cached_limiter = None
        _cached_limiter_config = None


def get_client_ip(request) -> str:
    """Use Cloudflare's single client-IP header only behind a trusted proxy.

    The proxy peer must match an explicit deployment CIDR. Otherwise, ignore
    every forwarding header (including X-Forwarded-For and CF-Connecting-IP)
    and use the socket peer.
    """
    peer = (request.META.get('REMOTE_ADDR', '') or '').strip()
    try:
        peer_ip = ipaddress.ip_address(peer)
    except ValueError:
        return peer

    trusted_proxy_cidrs = getattr(settings, 'TRUSTED_PROXY_CIDRS', ())
    if not any(peer_ip in network for network in trusted_proxy_cidrs):
        return peer

    forwarded_ip = request.META.get('HTTP_CF_CONNECTING_IP', '').strip()
    if forwarded_ip:
        try:
            return str(ipaddress.ip_address(forwarded_ip))
        except ValueError:
            logger.debug('Ignoring malformed CF-Connecting-IP header.')

    return peer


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
    as well as standard DRF rates ('5/min', '5/hour'), plus optional burst
    limits configured via ``THROTTLE_BURST_RATES``.

    When ``REDIS_URL`` (or ``RATE_LIMIT_REDIS_URL``) is configured, request
    accounting runs atomically inside Redis via Lua scripting using Redis
    server-side ``TIME`` so limits remain exact across multiple workers.

    If shared rate-limit storage is unreachable:
    - Sensitive scopes ALWAYS fail closed with HTTP 429 and a bounded Retry-After.
    - Non-sensitive scopes (analytics, search, helpful) also fail closed by
      default unless ``THROTTLE_FAIL_OPEN_NON_SENSITIVE=True`` is explicitly set.
    """

    def __init__(self):
        super().__init__()
        self._retry_after_seconds: Optional[float] = None

    def parse_rate(self, rate):
        parsed = parse_rate_string(rate)
        if parsed != (None, None):
            return parsed
        return super().parse_rate(rate)

    def get_burst_rate(self, scope: Optional[str]) -> Optional[str]:
        if not scope:
            return None
        burst_rates = getattr(settings, 'THROTTLE_BURST_RATES', None) or {}
        return burst_rates.get(scope)

    def get_rate_rules(self, scope: Optional[str]) -> list[tuple[int, int]]:
        rules: list[tuple[int, int]] = []
        burst_rate = self.get_burst_rate(scope)
        if burst_rate:
            num, dur = self.parse_rate(burst_rate)
            if num is not None and dur:
                rules.append((num, dur))
        sustained_rate = self.get_rate()
        if sustained_rate:
            num, dur = self.parse_rate(sustained_rate)
            if num is not None and dur:
                rules.append((num, dur))
        return rules

    def get_ident(self, request):
        return get_client_ip(request)

    def get_rate_limit_key_ident(self, request) -> str:
        """Per-user key for authenticated requests; per-IP key for anonymous requests."""
        user = getattr(request, 'user', None)
        if user is not None and getattr(user, 'is_authenticated', False):
            return f'user:{user.pk}'
        return f'ip:{self.get_ident(request)}'

    def _handle_storage_error(self, scope: Optional[str], exc: Exception) -> bool:
        fail_open_non_sensitive = bool(getattr(settings, 'THROTTLE_FAIL_OPEN_NON_SENSITIVE', False))
        wait_seconds = int(getattr(settings, 'THROTTLE_FAIL_CLOSED_WAIT_SECONDS', 60))
        if (
            fail_open_non_sensitive
            and scope in NON_SENSITIVE_THROTTLE_SCOPES
            and scope not in SENSITIVE_THROTTLE_SCOPES
        ):
            logger.warning(
                'Rate throttle storage error (%s) on non-sensitive scope=%s; allowing request per THROTTLE_FAIL_OPEN_NON_SENSITIVE.',
                exc.__class__.__name__,
                scope,
            )
            return True

        logger.error(
            'Rate throttle storage error (%s) on scope=%s; rejecting request (fail-closed).',
            exc.__class__.__name__,
            scope,
        )
        self._retry_after_seconds = float(wait_seconds)
        raise Throttled(wait=wait_seconds) from exc

    def allow_request(self, request, view):
        self._retry_after_seconds = None
        scope = getattr(view, self.scope_attr, None)
        if not scope:
            return True
        self.scope = scope
        self.rate = self.get_rate()
        rules = self.get_rate_rules(scope)
        if not rules:
            return True

        limiter = get_redis_rate_limiter()
        if limiter is not None:
            ident = self.get_rate_limit_key_ident(request)
            try:
                result = limiter.check(scope=scope, ident=ident, rules=rules)
            except (RedisError, OSError, TimeoutError, RuntimeError) as exc:
                return self._handle_storage_error(scope, exc)
            if not result.allowed:
                self._retry_after_seconds = max(0.001, result.retry_after_seconds)
                return False
            return True

        # Local non-Redis fallback (development/unit tests without REDIS_URL).
        # Uses Django's configured cache (LocMemCache) and preserves DRF behavior.
        try:
            return super().allow_request(request, view)
        except Throttled:
            raise
        except Exception as exc:
            return self._handle_storage_error(scope, exc)

    def wait(self):
        if self._retry_after_seconds is not None:
            return max(1, int(math.ceil(self._retry_after_seconds)))
        return super().wait()


def _normalize_key_part(value: str) -> str:
    return re.sub(r'[^a-zA-Z0-9_.:-]', '_', (value or '').strip().lower())[:120]


def get_login_lockout_remaining(username: str, ip_address: str) -> int:
    """
    Returns remaining lockout seconds if the (username, ip) pair, account,
    or source IP is temporarily locked out after repeated failed logins, else 0.
    """
    norm_user = _normalize_key_part(username)
    norm_ip = _normalize_key_part(ip_address or 'unknown')

    ip_pair_lock_key = f'cafekhoj:login_lock:{norm_user}:{norm_ip}'
    acct_lock_key = f'cafekhoj:login_acct_lock:{norm_user}'
    ip_global_lock_key = f'cafekhoj:login_ip_lock:{norm_ip}'

    ttls = [
        int(val)
        for val in (
            _safe_cache_get(ip_pair_lock_key),
            _safe_cache_get(acct_lock_key),
            _safe_cache_get(ip_global_lock_key),
        )
        if val
    ]
    return max(ttls) if ttls else 0


def record_login_failure(username: str, ip_address: str) -> int:
    """
    Records a failed login attempt and applies progressive temporary lockouts:
    - Per account (15m window): 5 -> 5m (300s), 10 -> 15m (900s), 15 -> 30m (1800s)
    - Per IP (15m window): 20 -> 15m (900s)
    Returns lockout duration in seconds if triggered, else 0.
    """
    norm_user = _normalize_key_part(username)
    norm_ip = _normalize_key_part(ip_address or 'unknown')

    fail_key = f'cafekhoj:login_fail:{norm_user}:{norm_ip}'
    acct_fail_key = f'cafekhoj:login_acct_fail:{norm_user}'
    ip_fail_key = f'cafekhoj:login_ip_fail:{norm_ip}'

    limiter = get_redis_rate_limiter()
    if limiter is not None:
        try:
            pair_count = limiter.incr_with_ttl(fail_key, 900)
            acct_count = limiter.incr_with_ttl(acct_fail_key, 900)
            ip_count = limiter.incr_with_ttl(ip_fail_key, 900)
        except (RedisError, OSError, TimeoutError, RuntimeError) as exc:
            logger.error('Redis login failure increment failed (%s); falling back to cache.', exc.__class__.__name__)
            pair_count = (_safe_cache_get(fail_key) or 0) + 1
            _safe_cache_set(fail_key, pair_count, timeout=900)
            acct_count = (_safe_cache_get(acct_fail_key) or 0) + 1
            _safe_cache_set(acct_fail_key, acct_count, timeout=900)
            ip_count = (_safe_cache_get(ip_fail_key) or 0) + 1
            _safe_cache_set(ip_fail_key, ip_count, timeout=900)
    else:
        pair_count = (_safe_cache_get(fail_key) or 0) + 1
        _safe_cache_set(fail_key, pair_count, timeout=900)

        acct_count = (_safe_cache_get(acct_fail_key) or 0) + 1
        _safe_cache_set(acct_fail_key, acct_count, timeout=900)

        ip_count = (_safe_cache_get(ip_fail_key) or 0) + 1
        _safe_cache_set(ip_fail_key, ip_count, timeout=900)

    lock_seconds = 0
    if pair_count >= 15:
        pair_lock_seconds = 1800
    elif pair_count >= 10:
        pair_lock_seconds = 900
    elif pair_count >= 5:
        pair_lock_seconds = 300
    else:
        pair_lock_seconds = 0

    if pair_lock_seconds:
        _safe_cache_set(f'cafekhoj:login_lock:{norm_user}:{norm_ip}', pair_lock_seconds, timeout=pair_lock_seconds)
        logger.warning(
            'Progressive login lockout triggered for account=%s ip=%s failures=%s duration=%ss',
            norm_user,
            norm_ip,
            pair_count,
            pair_lock_seconds,
        )
        lock_seconds = max(lock_seconds, pair_lock_seconds)

    if acct_count >= 15:
        acct_lock_seconds = 1800
        _safe_cache_set(f'cafekhoj:login_acct_lock:{norm_user}', acct_lock_seconds, timeout=acct_lock_seconds)
        logger.warning(
            'Distributed account-level temporary lockout triggered for account=%s failures=%s duration=%ss',
            norm_user,
            acct_count,
            acct_lock_seconds,
        )
        lock_seconds = max(lock_seconds, acct_lock_seconds)

    if ip_count >= 20:
        ip_lock_seconds = 900
        _safe_cache_set(f'cafekhoj:login_ip_lock:{norm_ip}', ip_lock_seconds, timeout=ip_lock_seconds)
        logger.warning(
            'IP-level login lockout triggered for ip=%s failures=%s duration=%ss',
            norm_ip,
            ip_count,
            ip_lock_seconds,
        )
        lock_seconds = max(lock_seconds, ip_lock_seconds)

    return lock_seconds


def clear_login_failures(username: str, ip_address: str) -> None:
    norm_user = _normalize_key_part(username)
    norm_ip = _normalize_key_part(ip_address or 'unknown')
    _safe_cache_delete(f'cafekhoj:login_fail:{norm_user}:{norm_ip}')
    _safe_cache_delete(f'cafekhoj:login_lock:{norm_user}:{norm_ip}')
    _safe_cache_delete(f'cafekhoj:login_acct_fail:{norm_user}')
    _safe_cache_delete(f'cafekhoj:login_acct_lock:{norm_user}')
