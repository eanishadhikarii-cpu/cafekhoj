# Remaining Security Risks

## CK-SEC-002 — Pillow CVE-2026-137940 (MEDIUM — OPEN)

- **Installed version:** `pillow==13.0.0` (`backend/.venv`).
- **Advisory:** [CVE-2026-137940](https://nvd.nist.gov/vuln/detail/CVE-2026-137940) / GHSA-rr9w-vmjp-9cg9 (CWE-190 Integer Overflow in `src/_imagingmath.c` `DIV_I` and `MOD_I` when computing `INT32_MIN / -1` or `INT32_MIN % -1`, CVSS v4.0: 5.7 Medium).
- **Affected versions:** `Pillow <= 13.0.0`.
- **Patched release:** Upstream fix merged via PR [`#10641`](https://github.com/python-pillow/Pillow/pull/10641) (commit `f1d7ae17507a9131ee5f7599dd045a6ef4d40e08`), targeting `13.1.0`. However, **`13.1.0` is not yet released on PyPI** (`13.0.0` is the latest published stable release; `13.1.0.dev0` is pre-release/unreleased). This is why the GitHub Advisory lists no released patched version yet.
- **Exposure analysis (compensating controls only — NOT a patch):**
  - `backend/core/cloudinary_service.py` enforces `ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}`, `ALLOWED_IMAGE_MIME_TYPES = {'image/jpeg', 'image/png', 'image/webp'}`, and `ALLOWED_PILLOW_FORMATS = {'JPEG', 'PNG', 'WEBP'}`.
  - TIFF files are explicitly rejected even with matching extension and MIME type (verified by `test_cloudinary.py`).
  - Zero `ImageMath` usage anywhere in `backend/`.
  - `Image.MAX_IMAGE_PIXELS = 25_000_000` and `DecompressionBombWarning` promoted to error.
- **Status:** **OPEN.** Do **not** blindly pin `Pillow>=13.1.0` before the official stable release is published on PyPI, and do **not** suppress the advisory. Upgrade once the release tag containing `f1d7ae17507a9131ee5f7599dd045a6ef4d40e08` is published, then rerun tests and `pip-audit`.

## CK-SEC-006 — Distributed Redis Atomic Rate Limiting (LOW — IMPLEMENTED, NOT YET VERIFIED AGAINST REDIS)

- **Change implemented:** Replaced DRF's non-atomic cache get/set path with `RedisAtomicRateLimiter` (`backend/core/throttling.py`) when `REDIS_URL` (or `RATE_LIMIT_REDIS_URL`) is configured.
  - Atomic multi-rule sliding-window log Lua script (`SLIDING_WINDOW_LUA_SCRIPT`) using Redis server-side `TIME`.
  - All-or-nothing evaluation of optional burst (`THROTTLE_BURST_RATES`) + sustained (`DEFAULT_THROTTLE_RATES`) rules.
  - Per-user keying (`user:<pk>`) for authenticated requests and per-IP keying (`ip:<client_ip>`) for anonymous requests.
  - Accurate `Retry-After` from oldest in-window score.
  - Bounded key growth (`ZREMRANGEBYSCORE` + `PEXPIRE` on every rule and sequence key).
  - Cluster-safe hash tags (`{scope:ident}`) and SHA-256 truncation for long identifiers.
  - Explicit socket timeouts (`2s`), health check interval (`30s`), `retry_on_timeout=False`, lazy reconnect.
  - Atomic `INCR` + `EXPIRE` Lua helper for login failure counters.
- **Failure policy:**
  - **Sensitive scopes** (`login`, `register`, `otp_verify`, `otp_resend`, `password_reset_request`, `password_reset_confirm`, `token_refresh`, `upload`, `review_create`): ALWAYS fail closed with HTTP 429 and bounded `Retry-After` (`THROTTLE_FAIL_CLOSED_WAIT_SECONDS`, default `60`).
  - **Non-sensitive scopes** (`analytics`, `search`, `helpful`): ALSO fail closed by default. Operators may explicitly opt into availability-first degradation via `THROTTLE_FAIL_OPEN_NON_SENSITIVE=True` (never affects sensitive scopes).
- **Remaining gap:** Local environment has no `redis-server`, `docker`, `podman`, or accessible `wsl` (`Wsl/E_ACCESSDENIED`). `gh auth status` reports not logged into GitHub hosts, and no commits/pushes are authorized. An isolated `redis-throttle-tests` job using `redis:7-alpine` is configured in `.github/workflows/security-checks.yml`, and **10** real-Redis tests (including 10 independent OS processes via `ctx.Process` + `ctx.Queue` + `ctx.Barrier(10)`) are ready to run. **Do not claim multi-worker atomicity until that CI job executes and passes.**

## CK-SEC-003 — Staging/Production Environment & Trusted Proxy CIDRs (INFORMATIONAL — NOT VERIFIED)

- `TRUSTED_PROXY_CIDRS` defaults to empty (`[]`).
- Render's ingress is Cloudflare-backed and routed through internal load balancers; Render does not publish static internal ingress peer CIDRs.
- Local tests verify: empty config ignores forwarding headers, untrusted peers cannot spoof client IPs, IPv4/IPv6 CIDR matching works, malformed and multi-value `CF-Connecting-IP` values fall back to `REMOTE_ADDR`, and `X-Forwarded-For` is ignored.
- **Exact staging evidence required before configuring `TRUSTED_PROXY_CIDRS`:**
  1. Log/capture the actual `REMOTE_ADDR` seen by Gunicorn behind Render ingress for both IPv4 and IPv6 test requests from a controlled client.
  2. Verify `HTTP_CF_CONNECTING_IP` equals the real client IP while a forged `HTTP_X_FORWARDED_FOR` header is ignored.
  3. Confirm internal Render service-to-service traffic (if any) is excluded from trusted ranges or cannot spoof `CF-Connecting-IP`.
  4. Record the verified CIDR blocks and repeat the untrusted-peer, malformed-header, and multi-value header checks in staging.

## Intentional Configuration Warning

- `SECURE_HSTS_PRELOAD=False` remains the sole `check --deploy` warning (`security.W021`). Preload is intentionally kept disabled until domain-wide HTTPS permanence is confirmed.
