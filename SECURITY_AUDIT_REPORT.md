# CafeKhoj — Security Audit Report

## 1. Executive Summary

This report reflects the verified state of **CafeKhoj** on branch `security/staging-hardening-2026-12-24` (PR #1).

- **Backend Security & Functional Tests:** **119 / 119 PASS** (`python backend/manage.py test tests`).
- **Django System & Deploy Checks:** `manage.py check` (**0 issues**), `manage.py makemigrations --check --dry-run` (**No changes detected**), `manage.py check --deploy` (**0 errors**; 1 intentional `security.W021` warning for `SECURE_HSTS_PRELOAD=False`).
- **Frontend Dependencies & Build:** `npm ci` + `npm audit` (**0 vulnerabilities** across 220 packages; `npm audit --json` reports `0` info/low/moderate/high/critical), `npx tsc --noEmit` (**PASS**), `npm run build` with Vite 8.4.5 (**PASS**).
- **Frontend Hardening Added:** React `ErrorBoundary` wrapping `<Routes>`, `?redirect=` open-redirect sanitization on `LoginPage`, and `!isBusiness` route guard on `BusinessDashboardPage`.
- **Python Dependency Audit (`pip-audit`):** **1 UNRESOLVED UPSTREAM ADVISORY** — `pillow 13.0.0` (`CVE-2026-137940`). GitHub Advisory Database currently lists no patched PyPI release. This is intentionally not suppressed in CI.

---

## 2. Unresolved Dependency Advisory: Pillow `CVE-2026-137940` (`GHSA-rr9w-vmjp-9cg9`)

- **Package & Version:** `pillow 13.0.0` (`pip-audit` reports `fix_versions: []`).
- **Advisory status checked:** GitHub Advisory Database lists affected versions `<= 13.0.0` and **no patched PyPI version** as of 24 December 2026. Upstream has published a source fix commit (`f1d7ae17507a9131ee5f7599dd045a6ef4d40e08`), but a release containing it is not yet listed as patched. Do not claim the dependency is fixed until a trusted patched release is published and verified.
- **Root Cause (Advisory Summary):** `ImageMath` integer divide and modulo operators (`DIV_I` / `MOD_I` in `src/_imagingmath.c`) guard against `0` divisor but not `INT32_MIN / -1` or `INT32_MIN % -1`, causing a `SIGFPE` crash (CWE-190) on crafted signed 32-bit mode-`I` TIFF images.
- **CafeKhoj Exposure Analysis:**
  1. CafeKhoj **does not invoke `PIL.ImageMath`** anywhere in the codebase (`backend/core/cloudinary_service.py` only calls `Image.open()`, `img.format`, and `img.verify()`).
  2. CafeKhoj **rejects TIFF uploads** and only accepts JPEG, PNG, and WEBP. Upload validation now checks file size, extension, declared MIME type, actual Pillow format, extension/content agreement, MIME/content agreement, positive dimensions, a 25-megapixel ceiling, image integrity, and Pillow decompression-bomb warnings/errors. The validation path does not invoke `PIL.ImageMath`.
- **Policy Decision:** Per security policy, `pillow` is **not** excluded from `pip-audit`, and the CI audit failure remains visible in `.github/workflows/security-checks.yml` (`backend-dependency-audit` job) until an upstream patched Pillow release is published.

---

## 3. Summary of Vulnerabilities Audited & Remediated (Rounds 1–3 + Final Hardening)

- **Authentication & JWT:** `HttpOnly`, `Secure` (prod), `SameSite=None` (cross-origin prod) cookies, `X-CSRFToken` enforcement (`CookieJWTAuthentication`), `PasswordVersionJWTAuthentication` & `PasswordAwareTokenRefreshSerializer` rejecting `is_suspended=True`, `is_active=False`, and pre-password-reset tokens, `token_blacklist` rotation, `LogoutView`, `30/min` refresh throttle, and `Cache-Control: no-store`.
- **Brute-Force & Abuse Protection:** `CafeKhojScopedRateThrottle` on login (`5/min`), registration (`5/hour`), OTP verify/resend, password reset, uploads (`20/min`), reviews (`10/hour`), search (`60/min`), helpful votes (`30/min` + 24h dedupe), and analytics (`60/min` + strict payload bounds), with progressive lockouts and Redis outage fallback.
- **Authorization & Business Logic:** Immutable `cafe` and `menu_category` ownership on `MenuItemDetailView`; `BusinessMembership` verification on `PromotionListCreateView` and `PromotionDetailView`; `owner`/`manager`-only subscription requests/cancellations; verified payment-reference replay rejection; `duration_days` validation (`1..3650`); `PublicUserSerializer` removing PII from public reviews.
- **Upload, URL & Headers:** `5 MB` cap, `MAX_IMAGE_PIXELS = 25_000_000`, Pillow format verification, `https://` / `http(s)://` URL validation, `SecurityHeadersMiddleware` (`Content-Security-Policy`, `Permissions-Policy`, `Referrer-Policy`), and strict `CORS_ALLOWED_ORIGINS` without wildcard regexes.

---

## 4. Remaining Risks & Production Verification Status

**Production verification is NOT yet complete.** Remaining items:
1. Upstream Pillow patch for `CVE-2026-137940` (`pillow 13.0.0`).
2. Render `cafekhoj-redis` (`REDIS_URL`) live connectivity verification on `cafekhoj-api`.
3. Applying `token_blacklist` migrations (`token_blacklist_outstandingtoken`, `token_blacklist_blacklistedtoken`) to Supabase PostgreSQL after backup.
4. Live browser verification of cross-origin `HttpOnly` cookies & `X-CSRFToken` between Vercel and Render on staging.
