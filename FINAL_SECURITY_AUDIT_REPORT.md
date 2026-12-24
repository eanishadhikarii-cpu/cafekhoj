# CafeKhoj — Final Security Audit Report

## 1. Executive Summary

This report consolidates the final security remediation on branch `security/staging-hardening-2026-12-24` (merged cleanly with `origin/main`, with all 5 merge conflicts resolved and staged, not yet committed/merged).

- **Backend & Security Tests:** **114 / 114 PASS** (`python backend/manage.py test tests`).
- **Django Checks:** `manage.py check` (**0 issues**), `manage.py check --deploy` (**0 errors**, 1 intentional `security.W021` warning for `SECURE_HSTS_PRELOAD=False`).
- **Frontend Dependencies & Build:** `npm ci` + `npm audit` (**0 vulnerabilities** across 220 packages), `npx tsc --noEmit` (**PASS**), `npm run build` with Vite 8.4.5 (**PASS**).
- **Python Dependency Audit (`pip-audit`):** **1 UNRESOLVED VULNERABILITY** — `pillow 13.0.0` (`CVE-2026-137940`) has no patched release on PyPI (`LATEST: 13.0.0`, empty `Fix Versions`).

---

## 2. Status Breakdown

### Fixed and Verified (Code & Local QA)
- **PR Merge Conflicts Resolved:** Resolved and staged all 5 conflicted files (`.github/workflows/security-checks.yml`, `backend/cafekhoj/settings.py`, `backend/core/authentication.py`, `backend/core/token_serializers.py`, `backend/core/urls.py`) while preserving all Round 1–3 security fixes, subscription management, and `main` changes.
- **Frontend Dependency Vulnerabilities (7 → 0):** Upgraded `react-router-dom` to `^7.18.8`, `vite` to `^8.4.5`, `@vitejs/plugin-react` to `^5.2.0`, and updated `frontend/vite.config.ts` `manualChunks` function syntax for Rolldown/Vite 8 compatibility. `npm audit` reports **0 vulnerabilities**.
- **JWT & Account Status Hardening:** Verified suspended/inactive user rejection on access tokens (`PasswordVersionJWTAuthentication`) and refresh tokens (`PasswordAwareTokenRefreshSerializer` + `CookieTokenRefreshView` returning `401` and clearing cookies), refresh throttling (`30/min`), `token_blacklist` rotation, password-change invalidation, and `HttpOnly` / `CSRF` / strict `CORS_ALLOWED_ORIGINS`.
- **Subscription & Access Control:** Verified `duration_days` validation (`1..3650`), owner/manager-only billing requests, payment reference replay rejection, menu item & promotion IDOR protections, public review PII removal, and Cloudinary/URL scheme validation.
- **GitHub Actions CI (`.github/workflows/security-checks.yml`):** Triggers on `pull_request` to `main` and `push` to `main` and `security/**`; executes `pip-audit`, `manage.py check --deploy`, `manage.py test tests`, `npm ci`, `npm audit --audit-level=high`, `tsc --noEmit`, and `npm run build`.

### Unresolved / Still Vulnerable
- **Pillow `CVE-2026-137940` (`pillow 13.0.0`):** `pip-audit -r backend/requirements.txt` reports `CVE-2026-137940` with **no Fix Versions**. `pip index versions Pillow` confirms `13.0.0` is the latest release on PyPI. Mitigated partially by `Image.MAX_IMAGE_PIXELS = 25_000_000`, 5 MB upload cap, and `JPEG`/`PNG`/`WEBP` allowlist in `backend/core/cloudinary_service.py`, but **remains unresolved** until an upstream Pillow patch is released.

### Waiting for Infrastructure Configuration & Manual Verification
- **Render Redis (`cafekhoj-redis` / `REDIS_URL`):** Must be verified on `cafekhoj-api` for multi-worker shared rate-limit state (local dev intentionally uses `LocMemCache` when `REDIS_URL` is unset).
- **Supabase Migrations (`token_blacklist`):** `rest_framework_simplejwt.token_blacklist` is installed in `INSTALLED_APPS`, but `token_blacklist_outstandingtoken` and `token_blacklist_blacklistedtoken` require running `python manage.py migrate --noinput` against staging/production PostgreSQL after backup verification.
- **Live Browser Cross-Origin Verification:** Real-browser `SameSite=None; Secure; HttpOnly` cookie, `X-CSRFToken`, and CORS tests between Vercel and Render on staging.
- **GitHub Actions Execution:** CI run on GitHub after pushing the resolved merge commit on `security/staging-hardening-2026-12-24`.
