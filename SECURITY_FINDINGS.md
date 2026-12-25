# Security Findings

## CK-SEC-001 — Scoped rate limits fail open when cache is unavailable

- **Severity:** MEDIUM
- **Affected file:** `backend/core/throttling.py`
- **Affected endpoints:** All routes using `CafeKhojScopedRateThrottle`, including login, registration, OTP, password reset, token refresh, uploads, reviews, search, and analytics.
- **Technical explanation:** `allow_request()` previously caught any cache exception and returned `True`. During Redis/cache outages, requests bypassed configured throttling, including brute-force and upload limits.
- **Evidence:** The implementation called `super().allow_request()` inside a broad exception handler that logged the failure and allowed the request. Existing outage test expected login to succeed in that condition.
- **Safe reproduction:** In the local Django test client, patch `core.throttling.cache.get` and `.set` to raise `ConnectionError`, then POST to the synthetic login endpoint. The post-fix result is `429`. The pre-fix behavior was source-verified and reflected in the old test expectation, but was not rerun during this assessment.
- **Potential impact:** Increased password guessing, OTP/reset abuse, and resource consumption when shared rate-limit storage is down.
- **Recommended remediation:** Fail closed with a bounded retry response while the cache is unavailable; restore shared Redis-backed limits for multi-worker production deployments.
- **Fix implemented:** The throttle now raises DRF `Throttled(wait=60)` after logging the cache exception. No auth or permission checks were removed.
- **Regression test:** `backend/tests/security/test_second_round_penetration.py::test_redis_cache_outage_fails_closed_for_login_throttle`.
- **Retest result:** Passed in isolation and as part of the full backend suite. Behavior under a real Render Redis outage remains unverified.

## CK-SEC-002 — Pillow CVE-2026-137940 dependency advisory

- **Severity:** MEDIUM (upstream advisory)
- **Affected file:** `backend/requirements.txt` (`Pillow>=10.0.0`, no upper pin); current inspected runtime reports Pillow 13.0.0.
- **Affected endpoint:** Image upload routes, including `/api/v1/uploads/image/` and cafe photo upload.
- **Technical explanation:** GitHub's reviewed advisory marks Pillow versions through 13.0.0 affected and currently lists no patched release. The flaw can raise a hardware exception when `ImageMath` divides or takes modulo on specific signed 32-bit image data.
- **Evidence:** CafeKhoj validates images in `backend/core/cloudinary_service.py`, rejects TIFF and accepts only JPEG/PNG/WEBP, and does not call `PIL.ImageMath`. Its validation checks size, dimensions, format agreement, and image integrity.
- **Safe reproduction:** No crash payload was run. Static source review confirmed the required `ImageMath` operation is absent and TIFF input is rejected.
- **Potential impact:** If future code invokes vulnerable `ImageMath` over attacker-controlled mode-I image data, the process may crash. Current upload validation blocks the described TIFF route, reducing direct reachability.
- **Recommended remediation:** Track the upstream patch, update to a verified fixed release once published, then rerun upload and dependency tests. Do not install an unverified version.
- **Fix implemented:** None; no upstream patched version was listed when checked.
- **Regression test:** Existing upload security tests cover disallowed formats and spoofed files; they do not prove the upstream library flaw is patched.
- **Retest result:** Advisory remains open. `pip-audit` could not complete because its environment bootstrap requires network access.

## CK-SEC-003 — Production security controls are not live-verified

- **Severity:** INFORMATIONAL (verification gap)
- **Affected files/endpoints:** `backend/cafekhoj/settings.py`, browser auth flows, throttled APIs, all production routes.
- **Technical explanation:** Local checks cannot establish production environment values, shared Redis operation across workers, live cookie/CSRF behavior across Vercel and Render, or database migration state.
- **Evidence:** Read-only public health/OPTIONS requests failed before an HTTP response. No authenticated production access was used. The settings define secure production defaults and explicit CORS origins, but runtime values and browser behavior were not observed.
- **Safe reproduction:** Not applicable; requires an authorized staging environment and synthetic accounts.
- **Potential impact:** Misconfigured deployment values or an unshared/unavailable cache could weaken controls or disrupt requests.
- **Recommended remediation:** Complete `PRODUCTION_SECURITY_CHECKLIST.md` in staging and record observations before production sign-off.
- **Fix implemented:** None; this is an environment verification item.
- **Regression test:** Local Django tests cover related behavior but cannot replace browser or production configuration checks.
- **Retest result:** Not verified in production.

## CK-SEC-004 — Caller-controlled forwarded IP bypassed IP-scoped limits

- **Severity:** MEDIUM
- **Affected files:** `backend/core/views.py`, `backend/core/throttling.py`
- **Affected endpoints:** Login and other routes using `CafeKhojScopedRateThrottle`; progressive login lockout and device/audit IP capture.
- **Technical explanation:** The old helper trusted the first `X-Forwarded-For` entry. A caller can supply that header before proxy hops append addresses, which lets requests appear under attacker-chosen IP identities. DRF's default ident also used the raw forwarded chain.
- **Evidence:** Source review found first-entry extraction in `get_client_ip()` and DRF's default XFF-based identity. Render documents Cloudflare and load-balancer proxying; Cloudflare documents that XFF can include caller-supplied chain entries and recommends a trusted single-address header for visitor IPs.
- **Safe reproduction:** A synthetic `RequestFactory` request with spoofed XFF and a valid `CF-Connecting-IP` uses `REMOTE_ADDR` by default. With a test-only trusted proxy CIDR that matches `REMOTE_ADDR`, it uses the validated CF address for lockout and throttle identity. A non-matching peer and malformed CF value fall back to `REMOTE_ADDR`.
- **Potential impact:** IP-scoped controls can be bypassed or manipulated, weakening brute-force controls and polluting logs/device fingerprints.
- **Recommended remediation:** Trust a validated `CF-Connecting-IP` only when the Render ingress path is confirmed; otherwise fall back to the socket peer. Confirm ingress behavior in staging.
- **Fix implemented:** Shared `get_client_ip()` validates `CF-Connecting-IP` only when `REMOTE_ADDR` matches an explicitly configured `TRUSTED_PROXY_CIDRS`; it ignores XFF and otherwise falls back to `REMOTE_ADDR`. The throttle overrides `get_ident()` to use it. The trusted CIDR list defaults empty.
- **Regression test:** `test_client_ip_ignores_spoofed_x_forwarded_for`.
- **Retest result:** Passed locally, including untrusted peer, trusted test CIDR, spoofed XFF, and malformed header cases. Actual Render ingress CIDRs and header behavior are not verified because public network requests were blocked.

## CK-SEC-005 — Production default host and origin lists were broader than needed

- **Severity:** LOW
- **Affected file:** `backend/cafekhoj/settings.py`
- **Affected endpoints:** All Django routes, browser CORS and CSRF checks.
- **Technical explanation:** Source defaults included every `.onrender.com` host and local development origins even when `DEBUG=False`. Explicit environment overrides may still set production values; those values were unavailable for inspection.
- **Evidence:** Previous defaults listed `.onrender.com` and localhost origins unconditionally. The current source uses exact CafeKhoj defaults, adds Render's exact `RENDER_EXTERNAL_HOSTNAME`, and includes localhost origins only in debug mode.
- **Safe reproduction:** Unit test inspects the production default lists and confirms they exclude wildcard Render hosts and local origins, while debug defaults include local origins.
- **Potential impact:** A broader Host allowlist increases Host-header attack surface; production CORS/CSRF origin lists could unnecessarily trust local development origins.
- **Recommended remediation:** Keep explicit production environment values narrow and verify them in the Render dashboard without exposing secrets.
- **Fix implemented:** Removed `.onrender.com` from the default allowlist; made local CORS/CSRF origins conditional on `DEBUG`.
- **Regression test:** `test_production_defaults_exclude_development_origins_and_wildcard_render_hosts`.
- **Retest result:** Passed locally. Effective production environment values remain unverified.

## CK-SEC-006 — DRF throttle history updates are not atomic under concurrency

- **Severity:** LOW (known limitation)
- **Affected file:** `backend/core/throttling.py` (uses DRF `ScopedRateThrottle` history behavior)
- **Affected endpoints:** All scoped throttles.
- **Technical explanation:** DRF reads a rate history, checks it, then writes the updated history as separate cache operations. Concurrent requests can read the same prior history and exceed the configured limit slightly.
- **Evidence:** Current installed DRF source uses separate `cache.get()` and `cache.set()` calls. DRF documentation explicitly describes this as non-atomic and subject to race conditions under high concurrency.
- **Safe reproduction:** No concurrency load was run. This was source-verified; a real Redis concurrency test needs an isolated Redis service.
- **Potential impact:** Short bursts may exceed configured rates. DRF says its application throttles are not a security boundary against brute force or denial of service.
- **Recommended remediation:** Retain throttles as a coarse control; add atomic gateway/Redis-script enforcement for strict abuse limits if the risk model requires it.
- **Fix implemented:** None; replacing the limiter requires an atomic shared-store design and staging verification.
- **Regression test:** Normal sequential throttle behavior and cache-failure behavior pass locally; no concurrency regression test was executed.
- **Retest result:** Concurrency behavior NOT VERIFIED against Redis.
