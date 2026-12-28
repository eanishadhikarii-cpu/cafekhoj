# CafeKhoj Anti-Bot & Brute-Force Security Report

## 1. Executive Summary

CafeKhoj now has a layered anti-bot, brute-force, and administrator security architecture built on top of the existing Django REST Framework + Redis/cache throttling infrastructure (`backend/core/throttling.py`) and React/TypeScript frontend.

## 2. Implemented Controls

### 2.1 Cloudflare Turnstile Integration (Managed Mode)
- **Backend Verification Service:** `backend/business/security/turnstile.py` (`verify_turnstile_token(token, remote_ip, expected_action=None)`)
  - Verifies tokens server-side against `https://challenges.cloudflare.com/turnstile/v0/siteverify` with configurable timeout (`TURNSTILE_TIMEOUT_SECONDS`, default `5.0s`).
  - Rejects missing, malformed, invalid, expired, and replayed tokens (SHA-256 token hash cached for 300s via `cache.add`).
  - Validates `hostname` against `TURNSTILE_ALLOWED_HOSTNAMES` (when configured) and `action` against `expected_action`.
  - Fails closed with HTTP `503` if `TURNSTILE_ENABLED=True` and `TURNSTILE_SECRET_KEY` is missing or Siteverify is unreachable; raises `RuntimeError` at Django startup if `DEBUG=False`, `IS_TESTING=False`, `TURNSTILE_ENABLED=True`, and `TURNSTILE_SECRET_KEY` is unset.
  - Never logs `TURNSTILE_SECRET_KEY` or raw Turnstile tokens.
- **Protected Backend Endpoints:**
  - `POST /api/v1/auth/login/` (`action="login"`)
  - `POST /api/v1/auth/admin/login/` (`action="admin_login"`)
  - `POST /api/v1/auth/register/` (`action="register"`)
  - `POST /api/v1/auth/verify-otp/` (`action="verify_otp"`)
  - `POST /api/v1/auth/resend-otp/` (`action="resend_otp"`)
  - `POST /api/v1/auth/password-reset/` (`action="forgot_password"`)
  - `POST /api/v1/auth/password-reset/confirm/` (`action="reset_password"`)
  - `POST /api/v1/business/claims/` (`action="claim_cafe"`)
  - `POST /api/v1/subscriptions/inquire/` (`action="subscription_inquiry"`)
- **Frontend Widget:** `frontend/src/components/common/TurnstileWidget.tsx`
  - Loads Cloudflare's explicit API script (`https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit`).
  - Supports `light`, `dark`, and `auto` themes, token generation, expiration clearing, error callbacks, and programmatic reset (`resetKey`).
  - Reads only `VITE_TURNSTILE_SITE_KEY` (never `TURNSTILE_SECRET_KEY`).
  - Integrated into Login, Register, Verify Email / Resend OTP, and Forgot Password / Reset Password flows in `frontend/src/pages/AuthPages.tsx`.

### 2.2 Layered Rate Limiting & Progressive Lockouts
- **Throttling Scopes (`backend/cafekhoj/settings.py` & `backend/core/throttling.py`):**
  - `login`: `5/min` (plus progressive lockouts)
  - `admin_login`: `10/15m`
  - `register`: `5/15m`
  - `otp_verify`: `5/15m` (plus 5-attempt challenge invalidation in `EmailOTP`)
  - `otp_resend`: `5/hour` (plus 60s cooldown and hourly cap in `ResendOTPView`)
  - `password_reset_request`: `10/15m` per IP + `3/15m` per account (generic `202` response prevents account enumeration)
  - `password_reset_confirm`: `5/15m`
  - `public_inquiry`: `5/15m`
- **Progressive Temporary Lockouts (`record_login_failure` / `get_login_lockout_remaining`):**
  - Per `(account, IP)` pair: `5` failures -> `300s` (5m), `10` failures -> `900s` (15m), `15` failures -> `1800s` (30m).
  - Distributed account threshold: `15` failures -> `1800s` (30m), preventing a single attacker IP from locking out a legitimate user's own IP at 5 failures while still stopping distributed credential stuffing.
  - Per-IP threshold: `20` failed login attempts in 15m -> `900s` (15m) IP lockout.
  - Successful authentication resets login failure counters via `clear_login_failures`.
  - All `429` lockout responses include `Retry-After` headers.

### 2.3 Trusted Reverse Proxy & Client IP Extraction
- `get_client_ip(request)` in `backend/core/throttling.py` trusts `CF-Connecting-IP` **only** when `REMOTE_ADDR` belongs to `TRUSTED_PROXY_CIDRS`.
- Untrusted peers cannot spoof `X-Forwarded-For` or `CF-Connecting-IP` to bypass IP rate limits.

### 2.4 Admin Protection & Security Monitoring
- **Dedicated Admin Login Endpoint:** `POST /api/v1/auth/admin/login/` (`AdminLoginView`) with `admin_login` throttling and non-admin rejection (`403`).
- **Admin MFA (configurable):** When `ADMIN_MFA_REQUIRED=True`, platform admin logins require an email OTP (`requires_admin_mfa: true`).
- **Shorter Admin Session Lifetimes:** Platform admin tokens use `ADMIN_ACCESS_TOKEN_LIFETIME_MINUTES` (default `30` minutes) and `ADMIN_REFRESH_TOKEN_LIFETIME_HOURS` (default `12` hours).
- **Security Event Telemetry:** `SecurityEvent` model (`backend/core/models.py`, migration `core/migrations/0006_securityevent.py`), `GET /api/v1/admin-api/security-events/`, and the **Security Monitor** tab in `frontend/src/pages/admin/AdminDashboardPage.tsx`.

## 3. Verification Results (Observed)

| Check | Command | Result |
|---|---|---|
| Django system check | `python manage.py check` | Passed (`0 issues`) |
| Migration consistency | `python manage.py makemigrations --check --dry-run` | Passed (`No changes detected`) |
| Anti-bot & brute-force tests | `python manage.py test tests.security.test_anti_bot_and_bruteforce` | Passed (`25/25` tests) |
| Full backend test suite | `python manage.py test tests` | Passed (`172` tests ran, `0` failures, `10` skipped) |
| Frontend TypeScript check | `npx tsc --noEmit` | Passed (`0` errors) |
| Frontend production build | `npm run build` | Passed (`vite v8.4.5`, built in `5.89s`) |

*(Note: The 10 skipped tests in the full backend suite are pre-existing isolated Redis integration tests skipped when `RATE_LIMIT_REDIS_URL` is not configured in the local test environment.)*

## 4. Production Deployment Configuration Checklist

1. **Render (Backend):**
   - Set `TURNSTILE_ENABLED=True`
   - Set `TURNSTILE_SECRET_KEY=<your Cloudflare Turnstile secret key>`
   - Set `TURNSTILE_ALLOWED_HOSTNAMES=cafekhoj.vercel.app`
   - Set `TRUSTED_PROXY_CIDRS=<verified Cloudflare/Render ingress proxy CIDRs>`
   - Optionally set `ADMIN_MFA_REQUIRED=True` once production SMTP is verified
   - Run `python manage.py migrate` to apply `core.0006_securityevent`
2. **Vercel (Frontend):**
   - Set `VITE_TURNSTILE_SITE_KEY=<your Cloudflare Turnstile public site key>`
   - Never expose `TURNSTILE_SECRET_KEY` in Vercel/Vite environment variables.
