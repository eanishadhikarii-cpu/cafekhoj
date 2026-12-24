# CafeKhoj — Production Deployment Checklist

## 1. Pre-Deployment Migration Plan (`token_blacklist`)
`rest_framework_simplejwt.token_blacklist` is enabled in `backend/cafekhoj/settings.py`. Before deploying to staging/production:
1. **Take a Supabase backup/snapshot** in the Supabase Dashboard (`tdjgckzsgkzeieklhwod`).
2. **Inspect pending migrations** without modifying data:
   `cd backend && python manage.py showmigrations token_blacklist`
   `cd backend && python manage.py migrate --plan`
3. **Verify existing tables** (`token_blacklist_outstandingtoken`, `token_blacklist_blacklistedtoken`) and apply:
   `cd backend && python manage.py migrate --noinput`
   (Or run `.github/workflows/migrate-production.yml` with `MIGRATE_PRODUCTION`).
4. **Risk:** Applying `token_blacklist` creates new tables and is non-destructive to existing data; however, deploying `LogoutView` / `BLACKLIST_AFTER_ROTATION=True` *before* migrating will cause `ProgrammingError` on `/api/v1/auth/logout/` and `/api/v1/auth/refresh/`.

---

## 2. Render Redis (`cafekhoj-redis`) & Environment Variables (`cafekhoj-api`)
- [ ] Attach `cafekhoj-redis` and set `REDIS_URL` on `cafekhoj-api` (without logging or committing the connection string).
- [ ] Verify `DEBUG=False`, 50+-char `SECRET_KEY`, `DATABASE_URL`, `ALLOWED_HOSTS=cafekhoj-api.onrender.com`.
- [ ] Verify `CORS_ALLOWED_ORIGINS=https://cafekhoj.vercel.app` (no wildcard regexes).
- [ ] Verify `CSRF_TRUSTED_ORIGINS=https://cafekhoj.vercel.app,https://cafekhoj-api.onrender.com`.
- [ ] Verify `JWT_COOKIE_SECURE=True`, `JWT_COOKIE_SAMESITE=None`, `CSRF_COOKIE_SAMESITE=None`.

---

## 3. Staging Verification & CI Gates
- [ ] Commit & push `security/staging-hardening-2026-12-24` (after user review) and verify `.github/workflows/security-checks.yml`.
- [ ] Address or formally track `pillow 13.0.0` (`CVE-2026-137940`) once an upstream patch is published.
- [ ] Verify in a live staging browser: login sets `HttpOnly`/`Secure`/`SameSite=None` cookies, `X-CSRFToken` is enforced on `POST`/`PATCH`/`DELETE`, refresh rotation + logout blacklisting work, and arbitrary `*.vercel.app` origins are rejected by CORS.
- [ ] Merge PR only after all checks pass and manual approval is granted.
