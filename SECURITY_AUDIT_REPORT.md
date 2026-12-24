# CafeKhoj Security Audit & Remediation Report (Rounds 1 & 2)

## 1. Executive Summary

- **Overall Security Condition:** Substantially hardened across authentication, JWT `HttpOnly` cookie sessions, CSRF protection, CORS origin allowlisting, role/object-level authorization, subscription/payment integrity, rate limiting, upload validation, security headers, and CI/CD workflows.
- **First-Round Vulnerabilities Reviewed:** All 8 first-round findings (`VULN-01` through `VULN-08`) were independently re-verified.
- **Second-Round Vulnerabilities Discovered & Fixed:** 7 additional findings (`VULN-09` through `VULN-15`) covering wildcard CORS with credentials, Redis cache outage crash risk, staff privilege boundary on billing/cancellations, verified payment-reference replay, unthrottled upload/review/search endpoints & helpful-vote inflation, unsafe `javascript:` / `http:` URLs in cafe/photo fields & missing `noopener`, and missing `Cache-Control: no-store` on auth responses.
- **Remaining Risks:** Live staging/production dynamic verification, Redis provisioning (`REDIS_URL`) on Render for multi-instance shared rate-limit state, `token_blacklist` database migration, and online dependency vulnerability audits (`npm audit` / `pip-audit`).

---

## 2. Previous Vulnerabilities Reviewed (Round 1)

| ID | Vulnerability | Severity | Round 2 Review Status | Notes |
|----|---------------|----------|-----------------------|-------|
| VULN-01 | Login Brute-Force & Missing Rate Limiting | Critical | Confirmed and fixed | `LoginView` uses `CafeKhojScopedRateThrottle` (`5/min`) + progressive lockout; Round 2 added Redis outage resilience (`_safe_cache_*`). |
| VULN-02 | Cross-Cafe Menu Item Authorization (IDOR) | High | Confirmed and fixed | `MenuItemDetailView` & `MenuItemListCreateView` enforce immutable `cafe` and matching `menu_category.cafe_id` for non-admins. |
| VULN-03 | Promotion Data Authorization | High | Confirmed and fixed | `PromotionListCreateView` checks `BusinessMembership` for non-active promos; `PromotionDetailView` enforces object-level access. |
| VULN-04 | OTP & Registration Abuse | High | Confirmed and fixed | Scoped throttling, `select_for_update()` in `EmailOTP.verify_otp`, keyed HMAC-SHA256 OTP hashes, and generic responses. |
| VULN-05 | Weak Device Identification | Medium | Confirmed and fixed | CSPRNG `crypto.randomUUID()` on frontend, server sanitization, and `AuditLog` tracking. |
| VULN-06 | Production HTTPS & Django Security Config | High | Confirmed and fixed | `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS=31536000`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `override=False`. |
| VULN-07 | JWT Tokens Stored in `localStorage` | High | Confirmed and fixed | Migrated to `HttpOnly` cookies + `X-CSRFToken` + `token_blacklist` rotation; Round 2 added `Cache-Control: no-store`. |
| VULN-08 | Public Analytics Endpoint Abuse | Medium | Confirmed and fixed | `60/min` throttle + strict `anonymous_session_id` regex and `metadata` size/key limits. |

---

## 3. New Vulnerabilities Discovered & Fixed (Round 2)

| ID | Vulnerability Name | Severity | Affected Files & Endpoints | Root Cause | Exploitation Scenario | Fix Implemented | Status |
|----|--------------------|----------|----------------------------|------------|-----------------------|-----------------|--------|
| VULN-09 | Wildcard CORS Regex Allowed with `CORS_ALLOW_CREDENTIALS=True` | High | `backend/cafekhoj/settings.py` | `CORS_ALLOWED_ORIGIN_REGEXES` permitted `https://*.vercel.app` alongside `CORS_ALLOW_CREDENTIALS=True`. | An attacker hosting a malicious app at `https://evil.vercel.app` could make credentialed cross-origin requests if cookies were `SameSite=None`. | Removed `CORS_ALLOWED_ORIGIN_REGEXES` wildcard; restricted CORS to explicit `CORS_ALLOWED_ORIGINS` entries. | Confirmed and fixed |
| VULN-10 | Redis Cache Outage Could Break Login/Throttling | Medium | `backend/core/throttling.py` | Direct `cache.get()` / `cache.set()` calls in lockout and throttle helpers raised unhandled exceptions if Redis was unavailable. | A transient Redis outage would cause `HTTP 500` on `/api/v1/auth/login/` and throttled endpoints. | Added `_safe_cache_get/set/delete` and `CafeKhojScopedRateThrottle.allow_request()` exception fallback with error logging. | Confirmed and fixed |
| VULN-11 | Cafe Staff Could Initiate Subscription/Cancellation Requests | Medium | `backend/business/views.py` (`/api/v1/subscriptions/inquire/`, `/request/`, `/cancel-request/`) | Views checked `BusinessMembership.objects.filter(cafe=cafe, user=request.user)` without restricting `role__in=('owner', 'manager')`. | A lower-privileged `staff` member of a cafe could submit billing requests or schedule subscription cancellations. | Restricted subscription inquiry, request, and cancellation endpoints to `role__in=('owner', 'manager')` or platform admins. | Confirmed and fixed |
| VULN-12 | Verified Payment Reference Replay | High | `backend/business/views.py` (`/api/v1/subscriptions/request/`) | `OwnerSubscriptionRequestCreateView` did not reject a `payment_reference` already marked `VERIFIED` in `SubscriptionPayment`. | An operator could resubmit an already-verified payment reference to trick manual review into approving a second period. | Added server-side check rejecting any `payment_reference` already `VERIFIED` in `SubscriptionPayment`. | Confirmed and fixed |
| VULN-13 | Unthrottled Upload/Review/Search Endpoints & Helpful-Vote Inflation | Medium | `backend/cafes/views.py`, `backend/reviews/views.py`, `backend/cafekhoj/settings.py` | `ImageUploadView`, `CafePhotoListCreateView`, `GlobalSearchView`, `CafeReviewListCreateView`, `ReviewReportView`, and `ReviewHelpfulView` lacked throttling/deduplication. | Authenticated or anonymous callers could spam uploads/reviews/search or repeatedly increment `helpful_count` on a single review. | Added scoped throttles (`upload: 20/min`, `review_create: 10/hour`, `search: 60/min`, `helpful: 30/min`) and 24-hour per-user `helpful` deduplication. | Confirmed and fixed |
| VULN-14 | Unsafe URL Schemes (`javascript:`) & Missing `rel="noopener noreferrer"` | Medium | `backend/cafes/views.py`, `backend/cafes/serializers.py`, `frontend/src/pages/AuthPages.tsx`, `frontend/src/pages/CafeDetailPage.tsx` | `image_url`, `cover_image_url`, and `website` lacked scheme validation; `AuthPages.tsx` used `target="_blank"` without `rel="noopener noreferrer"`. | Submitting `javascript:alert(1)` as a website or photo URL could create unsafe links if rendered. | Enforced `https://` on `image_url`/`cover_image_url`, `http(s)://` on social/website URLs, frontend `^https?://` guard on `cafe.website`, and `rel="noopener noreferrer"`. | Confirmed and fixed |
| VULN-15 | Missing `Cache-Control: no-store` on Auth/Profile Responses | Low | `backend/core/views.py` (`_set_auth_cookies`, `MeView`) | Login, token refresh, and `/auth/me/` responses lacked explicit `Cache-Control: no-store`. | Shared proxies or browser caches might retain sensitive user/session metadata. | Set `Cache-Control: no-store` on auth cookie responses and `MeView.get()`. | Confirmed and fixed |

---

## 4. Automated Tests Added

- **`backend/tests/security/test_second_round_penetration.py` (7 tests):**
  1. `test_cors_rejects_arbitrary_vercel_origin_and_allows_official_origin`
  2. `test_cookie_auth_enforces_csrf_on_unsafe_requests_and_sets_no_store`
  3. `test_redis_cache_outage_does_not_crash_login`
  4. `test_cafe_photo_and_website_reject_javascript_urls`
  5. `test_staff_cannot_submit_subscription_or_cancellation_and_payment_ref_cannot_replay`
  6. `test_review_helpful_deduplicates_per_user`
  7. `test_permission_matrix_across_roles` (Anonymous, Customer, Owner, Staff, Platform Admin)

---

## 5. Test Execution Results

### First-Round Results (Baseline Before Round 2)
- `python backend/manage.py test tests` — **94 tests ran, 94 passed, 0 failed, 0 errors, 0 skipped** (62 pre-existing + 32 Round 1 security tests).

### Second-Round Results (New Penetration & Regression Suite)
- `python backend/manage.py test tests.security.test_second_round_penetration` — **7 tests ran, 7 passed, 0 failed, 0 errors, 0 skipped**.

### Combined Test Results (After All Round 2 Edits)
- **Full Backend & Security Test Suite (`python backend/manage.py test tests`):** **PASS** — **101 tests ran, 101 passed, 0 failed, 0 errors, 0 skipped** (duration: 113.17s).
- **Django System Check (`python backend/manage.py check`):** **PASS** — `System check identified no issues (0 silenced).`
- **Django Deployment Check (`DEBUG=False ... python backend/manage.py check --deploy`):** **PASS** — 0 errors; 1 intentional `security.W021` warning (`SECURE_HSTS_PRELOAD=False`).
- **Frontend TypeScript & Build (`cd frontend; npx tsc --noEmit; npm run build`):** **PASS** — 0 TypeScript errors; Vite production bundle built cleanly.

### Checks Not Run or Blocked
- **`npm audit` (`cd frontend; npm audit`):** **BLOCKED** — Offline sandbox cannot reach `registry.npmjs.org` (`getaddrinfo ENOTFOUND registry.npmjs.org`).
- **`pip-audit` (`python -m pip_audit --version`):** **NOT RUN** — `No module named pip_audit` in local Python environment. Both `pip-audit` and `npm audit` are configured in `.github/workflows/security-checks.yml`.
- **`npm run lint`:** **NOT RUN** — No `lint` script is defined in `frontend/package.json` (`tsc && vite build` is used).

---

## 6. Dependency Audit Results

- **Python (`backend/requirements.txt`):** Not audited locally (`pip-audit` not installed); automated in `.github/workflows/security-checks.yml`.
- **Frontend (`frontend/package.json`):** Blocked locally by offline sandbox (`ENOTFOUND registry.npmjs.org`); automated in `.github/workflows/security-checks.yml` with `npm audit --audit-level=high`.

---

## 7. Remaining Risks

1. **Multi-Instance Rate Limiting (`REDIS_URL`):** Render must have `REDIS_URL` configured; otherwise Django uses `LocMemCache` (per-worker memory).
2. **Database Migration Pending:** `rest_framework_simplejwt.token_blacklist` requires running `python manage.py migrate --noinput` against Supabase PostgreSQL before deploying.
3. **Offline Dependency Audits:** `pip-audit` and `npm audit` must be executed in GitHub Actions (`.github/workflows/security-checks.yml`) or an online environment.
4. **Live Cross-Origin Staging Verification:** Browser cookie delivery (`SameSite=None; Secure; HttpOnly`) and CSRF header exchange between `https://cafekhoj.vercel.app` and `https://cafekhoj-api.onrender.com` must be verified in staging.

---

## 8. Deployment Requirements & Staging Verification Checklist

### Required Render Environment Variables (`cafekhoj-api`)
- `DEBUG=False`
- `SECRET_KEY=<50+-char-cryptographic-secret>`
- `DATABASE_URL=<supabase-postgresql-connection-string>`
- `REDIS_URL=<render-redis-connection-string>`
- `ALLOWED_HOSTS=cafekhoj-api.onrender.com`
- `CORS_ALLOWED_ORIGINS=https://cafekhoj.vercel.app`
- `CSRF_TRUSTED_ORIGINS=https://cafekhoj.vercel.app,https://cafekhoj-api.onrender.com`
- `JWT_COOKIE_SECURE=True`, `JWT_COOKIE_SAMESITE=None`, `CSRF_COOKIE_SAMESITE=None`

### Staging Verification Checklist
- [ ] Run `python manage.py migrate --noinput` on staging database (`token_blacklist` tables created).
- [ ] Run `.github/workflows/security-checks.yml` on GitHub Actions (`pip-audit` + `npm audit` pass).
- [ ] Verify login from `https://cafekhoj.vercel.app` sets `HttpOnly`, `Secure`, `SameSite=None` cookies and `csrftoken`.
- [ ] Verify `POST` mutations succeed with `X-CSRFToken` and fail with `403` without it.
- [ ] Verify refresh token rotation & logout blacklisting on staging.
- [ ] Verify arbitrary `*.vercel.app` origins are rejected by CORS.

---

## 9. Production Readiness Assessment

**Security improvements implemented; further verification required.**

CafeKhoj is **ready for staging deployment and verification**, and **not yet ready for production sign-off** until Redis (`REDIS_URL`), the `token_blacklist` database migration, online dependency audits (`pip-audit` / `npm audit`), and live staging cross-origin cookie/CSRF tests are verified.
