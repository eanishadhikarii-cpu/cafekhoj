from __future__ import annotations

import hashlib
import json
import logging
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Optional

from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger('cafekhoj.security')

CLOUDFLARE_SITEVERIFY_URL = 'https://challenges.cloudflare.com/turnstile/v0/siteverify'
TURNSTILE_REPLAY_TTL_SECONDS = 300


@dataclass(frozen=True)
class TurnstileResult:
    success: bool
    error_code: str = ''
    message: str = ''
    status_code: int = 200
    action: str = ''
    hostname: str = ''
    bypassed: bool = False


def _token_replay_cache_key(token: str) -> str:
    digest = hashlib.sha256(token.encode('utf-8')).hexdigest()
    return f'cafekhoj:turnstile:used:{digest}'


def _post_siteverify(verify_url: str, payload: dict[str, str], timeout_seconds: float) -> dict:
    encoded = urllib.parse.urlencode(payload).encode('utf-8')
    req = urllib.request.Request(
        verify_url,
        data=encoded,
        headers={'Content-Type': 'application/x-www-form-urlencoded'},
        method='POST',
    )
    with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
        return json.loads(resp.read().decode('utf-8'))


def verify_turnstile_token(
    token: Optional[str],
    remote_ip: Optional[str],
    expected_action: Optional[str] = None,
) -> TurnstileResult:
    """
    Verify a Cloudflare Turnstile token server-side via Siteverify.

    Fail-closed when TURNSTILE_ENABLED=True:
    - Rejects missing or non-string tokens.
    - Rejects replayed tokens using a short-lived cache entry.
    - Validates Cloudflare response `success`, `hostname` (when configured),
      and `action` (when `expected_action` is provided).
    - Never logs the secret key or raw Turnstile token.
    """
    if not getattr(settings, 'TURNSTILE_ENABLED', False):
        return TurnstileResult(success=True, bypassed=True)

    secret_key = (getattr(settings, 'TURNSTILE_SECRET_KEY', '') or '').strip()
    if not secret_key:
        logger.error('Turnstile is enabled but TURNSTILE_SECRET_KEY is not configured; failing closed.')
        return TurnstileResult(
            success=False,
            error_code='turnstile_not_configured',
            message='Security verification is temporarily unavailable. Please try again later.',
            status_code=503,
        )

    if not isinstance(token, str) or not token.strip():
        return TurnstileResult(
            success=False,
            error_code='missing_turnstile_token',
            message='Please complete the security verification challenge.',
            status_code=400,
        )

    clean_token = token.strip()
    if len(clean_token) > 4096:
        return TurnstileResult(
            success=False,
            error_code='invalid_turnstile_token',
            message='Security verification failed. Please retry.',
            status_code=400,
        )

    replay_key = _token_replay_cache_key(clean_token)
    try:
        if cache.get(replay_key):
            logger.warning('Rejected replayed Turnstile token (action=%s ip=%s).', expected_action or 'none', remote_ip or 'unknown')
            return TurnstileResult(
                success=False,
                error_code='replayed_turnstile_token',
                message='Security verification has already been used or expired. Please try again.',
                status_code=400,
            )
    except Exception as exc:
        logger.error('Cache read failed during Turnstile replay check (%s).', exc.__class__.__name__)

    verify_url = getattr(settings, 'TURNSTILE_VERIFY_URL', CLOUDFLARE_SITEVERIFY_URL)
    timeout_seconds = float(getattr(settings, 'TURNSTILE_TIMEOUT_SECONDS', 5.0))
    payload = {
        'secret': secret_key,
        'response': clean_token,
    }
    if remote_ip:
        payload['remoteip'] = str(remote_ip).strip()

    try:
        data = _post_siteverify(verify_url, payload, timeout_seconds)
    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
        logger.error(
            'Cloudflare Turnstile Siteverify request failed (%s) for action=%s.',
            exc.__class__.__name__,
            expected_action or 'none',
        )
        return TurnstileResult(
            success=False,
            error_code='turnstile_unavailable',
            message='Unable to verify security challenge right now. Please try again.',
            status_code=503,
        )

    if not isinstance(data, dict) or data.get('success') is not True:
        error_codes = data.get('error-codes', []) if isinstance(data, dict) else []
        safe_codes = [str(c) for c in error_codes[:5]] if isinstance(error_codes, list) else []
        logger.warning(
            'Turnstile verification rejected (action=%s ip=%s error_codes=%s).',
            expected_action or 'none',
            remote_ip or 'unknown',
            safe_codes,
        )
        return TurnstileResult(
            success=False,
            error_code='invalid_turnstile_token',
            message='Security verification failed or expired. Please try again.',
            status_code=400,
        )

    returned_hostname = str(data.get('hostname') or '').strip().lower()
    allowed_hostnames = [
        h.strip().lower()
        for h in (getattr(settings, 'TURNSTILE_ALLOWED_HOSTNAMES', None) or [])
        if str(h).strip()
    ]
    if allowed_hostnames and returned_hostname not in allowed_hostnames:
        logger.warning(
            'Turnstile hostname mismatch (expected_in=%s got=%s action=%s).',
            allowed_hostnames,
            returned_hostname or 'empty',
            expected_action or 'none',
        )
        return TurnstileResult(
            success=False,
            error_code='turnstile_hostname_mismatch',
            message='Security verification failed for this domain.',
            status_code=400,
            hostname=returned_hostname,
        )

    returned_action = str(data.get('action') or '').strip()
    if expected_action and returned_action != expected_action:
        logger.warning(
            'Turnstile action mismatch (expected=%s got=%s).',
            expected_action,
            returned_action or 'empty',
        )
        return TurnstileResult(
            success=False,
            error_code='turnstile_action_mismatch',
            message='Security verification action mismatch. Please reload and try again.',
            status_code=400,
            action=returned_action,
            hostname=returned_hostname,
        )

    try:
        added = cache.add(replay_key, 1, timeout=TURNSTILE_REPLAY_TTL_SECONDS)
        if not added:
            logger.warning('Concurrent Turnstile token replay blocked (action=%s).', expected_action or 'none')
            return TurnstileResult(
                success=False,
                error_code='replayed_turnstile_token',
                message='Security verification has already been used. Please try again.',
                status_code=400,
            )
    except Exception as exc:
        logger.error('Cache write failed during Turnstile replay recording (%s).', exc.__class__.__name__)

    return TurnstileResult(
        success=True,
        action=returned_action,
        hostname=returned_hostname,
    )
