# CafeKhoj — Authoritative Production Readiness Report

**Date:** 2026-12-24  
**Branch:** `main`  
**Base Commit SHA:** `9f4b54ec86b6234e627927a3f834a64eb2532af2` (working tree uncommitted)  
**Verdict:** **READY AFTER SPECIFIC BLOCKERS ARE RESOLVED** *(All code, security, frontend, and real PostgreSQL 18 verification tests pass; production deployment awaits live infrastructure provisioning, staging browser cookie/CSRF & SMTP verification, and Pillow `13.1.0` / risk acceptance.)*

---

## 1. Executive Summary

- **Full backend test suite (`manage.py test`):** **PASS** — **123/123 passed** on both SQLite `:memory:` and **real PostgreSQL 18.3**.
- **PostgreSQL 18 migration & concurrency testing:** **PASS** — 48/48 migrations applied cleanly, `verify_database` passed, and multi-threaded concurrency tests passed for `CafeIdSequence`, `assign_and_activate_subscription`, and `process_subscriptions_lifecycle`.
- **Critical PostgreSQL bugs discovered & fixed:** Testing against real PostgreSQL 18 caught `NotSupportedError: FOR UPDATE cannot be applied to the nullable side of an outer join` in `AdminSubscriptionRequestReviewView` and `retry_pending_notification_emails` (hidden by SQLite). Both were fixed with `select_for_update(of=('self',))`.
- **Frontend:** **PASS** — `tsc --noEmit`, `vite build` (`2141` modules, `4.76s`), and online `npm audit` (`0 vulnerabilities`).
- **Remaining external/upstream blockers:** Pillow `13.0.0` `CVE-2026-137940` (no stable patch published yet; `ImageMath` is unused), unverified live `REDIS_URL`/hourly Render Cron Job, unverified live cross-origin browser cookie/CSRF flow, and unverified live SMTP delivery.

---

## 2. Repository State & Changes

- **Branch:** `main` @ `9f4b54ec86b6234e627927a3f834a64eb2532af2` (no secrets, `.env` gitignored and confirmed via `git check-ignore`).
- **Modified files (uncommitted):**
  1. `backend/cafekhoj/settings.py` — Removed duplicate `CACHES` block overriding `IS_TESTING`.
  2. `backend/core/email.py` — HTML-escaped `first_name`, `recipient_name`, and `support_contact` in OTP & password-reset emails.
  3. `backend/business/views.py` —
     - Fixed promotion entitlement bypass (`PromotionListCreateView` & `PromotionDetailView` unconditionally enforce `get_cafe_entitlements`).
     - Enforced `_parse_duration_days()` (`1..3650`) across `AdminSubscriptionActionView` (`upgrade`, `downgrade`, `extend`, `renew`, `reactivate`).
     - Filtered `privilege_overrides` keys against `PRIVILEGE_KEYS` in `customize_privileges` and `AdminSubscriptionRequestReviewView`.
     - **PostgreSQL fix:** Added `of=('self',)` to `SubscriptionRequest.objects.select_for_update(of=('self',)).select_related(...)` in `AdminSubscriptionRequestReviewView`.
  4. `backend/business/entitlements.py` —
     - **PostgreSQL fix:** Added `of=('self',)` to `Notification.objects.select_for_update(skip_locked=True, of=('self',))` in `retry_pending_notification_emails`.
  5. `backend/tests/security/test_promotion_authorization.py` — Added 9-case promotion entitlement matrix.
  6. `backend/tests/test_extended_e2e.py` — Updated `test_promotion_create_and_security` with an active subscription and missing `timedelta`/`timezone` imports.
  7. `backend/tests/test_subscriptions.py` — Added duration validation, override filtering, and email HTML escaping regression tests.

---

## 3. Complete Verification Matrix

| Check / Area | Status | Evidence |
| --- | --- | --- |
| Diff & secrets hygiene (Phase 1) | **PASS** | `git diff` reviewed; `.gitignore` ignores `**/.env`; zero secrets/tokens in diff. |
| Backend venv (`pip check`) | **PASS** | `No broken requirements found.` (`Django 6.0.9`, `cloudinary 1.49.0`, `psycopg2-binary 2.9.13`, `redis 6.4.0`). |
| Django checks (`check`, `makemigrations --check`, `check --deploy`) | **PASS** | 0 errors; `No changes detected`; 1 warning (`security.W021`: `SECURE_HSTS_PRELOAD` defaults `False`). |
| Backend suite on SQLite `:memory:` | **PASS** | **123 ran, 123 passed, 0 failed, 0 errors** (`111.614s`). |
| PostgreSQL 18 fresh migrations (48/48) & `verify_database` | **PASS** | Applied all 48 migrations (incl. `token_blacklist`, `cafes.0006_backfill_cafe_codes`) to disposable PG 18.3 (`127.0.0.1:5433/cafekhoj_test`). |
| PostgreSQL 18 concurrency tests | **PASS** | `CafeIdSequence` (10 threads → 10 unique codes `CK-000001..CK-000010`), `assign_and_activate_subscription` (6 threads → 1 active sub), `process_subscriptions_lifecycle` (5 threads → `expired=1, restored=1`). |
| Backend suite on PostgreSQL 18.3 | **PASS** | **123 ran, 123 passed, 0 failed, 0 errors** (`112.400s`) after `select_for_update(of=('self',))` fix. |
| Frontend TypeScript & Vite build | **PASS** | `npm.cmd run build` (`tsc && vite build`): exit 0, `2141 modules`, `4.76s`. |
| Frontend `npm audit` (online) | **PASS** | `found 0 vulnerabilities` (exit 0). |
| Backend `pip-audit` (online) | **FAIL** | `1` known vulnerability: `pillow 13.0.0` — `CVE-2026-137940` (no fix version published on PyPI yet). |
| Pillow `CVE-2026-137940` exposure | **ACCEPTED RISK** *(pending upstream)* | Integer overflow in `PIL.ImageMath` patched in unreleased `13.1.0` (`13.1.0.dev0`, expected Jan 2, 2027). CafeKhoj **never imports or calls `ImageMath`**. `cloudinary_service.py` enforces 5 MB limit, `MAX_IMAGE_PIXELS = 25_000_000`, JPEG/PNG/WEBP only, and MIME/extension/binary checks (TIFF rejected). Do not suppress in `pip-audit`; upgrade to `Pillow>=13.1.0` upon release. |
| Promotion entitlement enforcement | **PASS** | Full 9-case matrix verified on both SQLite and PostgreSQL 18. |
| Auth, JWT, suspension, refresh throttle, CSRF (automated) | **PASS** | All `test_auth_and_security`, `test_jwt_hardening`, and security suite tests pass on PostgreSQL 18. |
| Live cross-origin browser cookie & CSRF (Vercel ↔ Render) | **NOT TESTED** | Requires staging HTTPS browser session. |
| Redis (`REDIS_URL`) provisioning on Render | **NOT TESTED** | Code supports `REDIS_URL` with 3s timeouts; live Render provisioning unverified. |
| Hourly Render Cron Job (`process_subscriptions`) | **NOT TESTED** | Code verified idempotent across 5 concurrent PG18 threads; Render Cron Job (`0 * * * *`) must be provisioned in Render Dashboard. |
| Live SMTP email delivery | **NOT TESTED** | Email formatting, HTML escaping, and retry logic pass unit tests; live Gmail SMTP credentials not tested. |

---

## 4. Required Manual Actions Before Production Deployment

1. **Render Web Service (`cafekhoj-api`):** Confirm `DEBUG=False`, 50+-char `SECRET_KEY`, `DATABASE_URL` (Supabase Session Pooler), `ALLOWED_HOSTS=cafekhoj-api.onrender.com`, `CORS_ALLOWED_ORIGINS=https://cafekhoj.vercel.app`, `CSRF_TRUSTED_ORIGINS=https://cafekhoj.vercel.app,https://cafekhoj-api.onrender.com`, `JWT_COOKIE_SECURE=True`, `JWT_COOKIE_SAMESITE=None`, `CSRF_COOKIE_SAMESITE=None`, `CLOUDINARY_*`, `REDIS_URL`, and SMTP `EMAIL_*`.
2. **Render Redis:** Provision Render Key Value (Redis) and attach `REDIS_URL`.
3. **Render Cron Job:** Create an hourly cron job (`0 * * * *`), root directory `backend`, build `pip install -r requirements.txt`, command `python manage.py process_subscriptions`, sharing production DB/email env vars.
4. **Supabase PostgreSQL:** Back up database, then run `.github/workflows/migrate-production.yml` (`MIGRATE_PRODUCTION`). Note: **Deploy the new code containing `select_for_update(of=('self',))` before reviewing subscription requests on PostgreSQL.**
5. **Vercel:** Confirm `VITE_API_URL=https://cafekhoj-api.onrender.com/api/v1` and verify live browser login, refresh rotation, logout blacklisting, CSRF rejection, CORS rejection, and suspended-account rejection.
6. **SMTP:** Send one test OTP and password-reset email using a test account to confirm live Gmail SMTP credentials.
7. **Pillow `CVE-2026-137940`:** Monitor PyPI for **Pillow `13.1.0`** (expected Jan 2, 2027), upgrade `backend/requirements.txt` to `Pillow>=13.1.0`, and re-run `pip check`, `pip-audit`, and `tests.test_cloudinary`.

---

## 5. Final Verdict

**READY AFTER SPECIFIC BLOCKERS ARE RESOLVED**

The codebase itself is **safe to commit** and verified against both SQLite and **real PostgreSQL 18.3** (`123/123` passing, including multi-threaded concurrency tests and two critical `select_for_update(of=('self',))` PostgreSQL fixes). Production deployment should wait until the manual infrastructure items (Redis, hourly Render Cron Job, Supabase backup + migration, live SMTP check, live staging browser cookie/CSRF check) and Pillow `13.1.0` upgrade or formal risk acceptance are completed.
