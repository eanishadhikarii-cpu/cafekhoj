# CafeKhoj — Open Security Findings & Untested Assumptions

This document lists every open code gap, infrastructure dependency, unexecuted audit, and untested assumption identified during the independent verification.

---

## Open Findings Register

### OPEN-01: Suspended Accounts (`is_suspended=True`) Not Rejected on Existing JWTs or Refresh
- **Severity:** Medium
- **Affected Files & Endpoints:** `backend/core/authentication.py` (`PasswordVersionJWTAuthentication.get_user`), `backend/core/token_serializers.py` (`PasswordAwareTokenRefreshSerializer.validate`), `/api/v1/auth/refresh/`, and all JWT-authenticated endpoints.
- **Evidence:** `LoginView.post()` checks `if user.is_suspended: return 403`, but `PasswordVersionJWTAuthentication.get_user()` only delegates to `super().get_user()` (which checks `user.is_active`, not `user.is_suspended`) and `password_changed_at`. Similarly, `PasswordAwareTokenRefreshSerializer.validate()` does not check `user.is_suspended`.
- **Reproduction Procedure:**
  1. Log in as a valid user to obtain `access` and `refresh` tokens.
  2. Set `user.is_suspended = True` (keeping `is_active = True`) via admin/DB.
  3. Call `GET /api/v1/auth/me/` with the existing `access` token or `POST /api/v1/auth/refresh/` with the `refresh` token — both continue succeeding until token expiry.
- **Recommended Remediation:** Check `if not user.is_active or user.is_suspended: raise AuthenticationFailed(...)` in `PasswordVersionJWTAuthentication.get_user()` and `raise serializers.ValidationError(...)` in `PasswordAwareTokenRefreshSerializer.validate()`.

### OPEN-02: Multi-Instance Rate Limiting Requires `REDIS_URL` Provisioning
- **Severity:** Medium
- **Affected Files & Endpoints:** `backend/cafekhoj/settings.py` (`CACHES`), all throttled endpoints.
- **Evidence:** When `REDIS_URL` is unset, `CACHES` defaults to `LocMemCache` (per-process memory).
- **Reproduction Procedure:** Deploy Render with multiple web workers/instances without `REDIS_URL`; brute-force requests hit separate worker caches.
- **Recommended Remediation:** Provision Redis on Render and set `REDIS_URL` in Render environment variables.

### OPEN-03: `token_blacklist` Database Migration Pending on Target PostgreSQL
- **Severity:** Medium
- **Affected Files & Endpoints:** `backend/cafekhoj/settings.py` (`INSTALLED_APPS`), `LogoutView`, `CookieTokenRefreshView`.
- **Evidence:** `rest_framework_simplejwt.token_blacklist` was added to `INSTALLED_APPS`, requiring `python manage.py migrate --noinput` against Supabase PostgreSQL before deployment.
- **Reproduction Procedure:** Calling `POST /api/v1/auth/logout/` or `POST /api/v1/auth/refresh/` against an unmigrated PostgreSQL database raises `ProgrammingError` (missing `token_blacklist_*` tables).
- **Recommended Remediation:** Run `python manage.py migrate --noinput` on staging/production before routing live traffic.

### OPEN-04: Dependency Vulnerability Audits (`pip-audit`, `npm audit`) Not Executed
- **Severity:** Medium
- **Affected Files:** `backend/requirements.txt`, `frontend/package.json`, `frontend/package-lock.json`.
- **Evidence:** `npm audit` was blocked by offline sandbox (`ENOTFOUND registry.npmjs.org`) and `pip_audit` is not installed locally.
- **Reproduction Procedure:** Run `npm audit` / `pip-audit` in the current offline environment.
- **Recommended Remediation:** Run `.github/workflows/security-checks.yml` on GitHub Actions and remediate any High/Critical advisories.

### OPEN-05: `CookieTokenRefreshView` Lacks Explicit Rate Throttling
- **Severity:** Low
- **Affected Files & Endpoints:** `backend/core/views.py` (`CookieTokenRefreshView`), `POST /api/v1/auth/refresh/`.
- **Evidence:** `CookieTokenRefreshView` has `throttle_classes` unset, unlike `LoginView`, `RegisterView`, and OTP endpoints.
- **Reproduction Procedure:** Send rapid `POST /api/v1/auth/refresh/` requests; no `HTTP 429` throttle is triggered.
- **Recommended Remediation:** Apply `CafeKhojScopedRateThrottle` with a `token_refresh` scope (e.g., `30/min`).

### OPEN-06: Admin `duration_days` Unclamped in Subscription Assignment/Review
- **Severity:** Low
- **Affected Files & Endpoints:** `backend/business/views.py` (`AdminAssignSubscriptionView`, `AdminSubscriptionRequestReviewView`).
- **Evidence:** `duration_days = int(...)` accepts negative or extreme integers from an admin payload.
- **Reproduction Procedure:** Admin posts `duration_days: -10` or `999999` to `/api/v1/admin-api/subscriptions/assign/`.
- **Recommended Remediation:** Validate `1 <= duration_days <= 3650` and return HTTP 400 on out-of-range values.

### OPEN-07: Live Cross-Origin `HttpOnly` Cookie & CSRF Behavior Unverified in Browser
- **Severity:** Medium (Untested Assumption)
- **Affected Files & Endpoints:** `backend/cafekhoj/settings.py`, `frontend/src/services/api.ts`, Vercel (`https://cafekhoj.vercel.app`) ↔ Render (`https://cafekhoj-api.onrender.com`).
- **Evidence:** Automated tests run against Django's local `APIClient` over HTTP; real-browser third-party cookie / `SameSite=None; Secure` / `X-CSRFToken` behavior across Vercel and Render has not been executed on staging.
- **Reproduction Procedure:** N/A (requires live staging HTTPS environment).
- **Recommended Remediation:** Execute the staging browser verification checklist before production sign-off.
