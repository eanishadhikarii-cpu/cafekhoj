# CafeKhoj — Security Deployment Checklist

## 1. Pre-Deployment Supabase PostgreSQL Migration Plan
- **Verified locally (disposable SQLite DB):** `migrate --noinput` cleanly creates `token_blacklist_blacklistedtoken` and `token_blacklist_outstandingtoken` with `makemigrations --check --dry-run` reporting `No changes detected`.
- **Production/Staging Steps (Do NOT run automatically without backup):**
  1. Create a Supabase database backup/snapshot in the Supabase Dashboard.
  2. Inspect pending migrations: `cd backend && python manage.py showmigrations token_blacklist && python manage.py migrate --plan`
  3. Apply migrations: `cd backend && python manage.py migrate --noinput` (or run `.github/workflows/migrate-production.yml` with `MIGRATE_PRODUCTION`).

---

## 2. Render (`cafekhoj-api`) & Redis (`cafekhoj-redis`) Checklist
- [ ] Verify `cafekhoj-redis` is attached and `REDIS_URL` is configured on `cafekhoj-api` (currently **unverified** in live Render environment).
- [ ] Verify `DEBUG=False`, 50+-char `SECRET_KEY`, `DATABASE_URL`, `ALLOWED_HOSTS=cafekhoj-api.onrender.com`.
- [ ] Verify `CORS_ALLOWED_ORIGINS=https://cafekhoj.vercel.app` (no wildcard regexes).
- [ ] Verify `CSRF_TRUSTED_ORIGINS=https://cafekhoj.vercel.app,https://cafekhoj-api.onrender.com`.
- [ ] Verify `JWT_COOKIE_SECURE=True`, `JWT_COOKIE_SAMESITE=None`, `CSRF_COOKIE_SAMESITE=None`.

---

## 3. Staging Browser & CI Sign-Off Checklist
- [ ] Confirm `.github/workflows/security-checks.yml` runs on PR #1 (`backend-checks`, `backend-tests`, `frontend-checks` pass; `backend-dependency-audit` tracks `CVE-2026-137940` until upstream Pillow patch).
- [ ] Verify in a live staging browser: login sets `HttpOnly`/`Secure`/`SameSite=None` cookies, `X-CSRFToken` is enforced on unsafe requests, refresh rotation & logout blacklisting succeed, and unauthorized origins are rejected by CORS.
- [ ] Obtain manual approval before merging PR #1 (`security/staging-hardening-2026-12-24` → `main`) or deploying to production.
