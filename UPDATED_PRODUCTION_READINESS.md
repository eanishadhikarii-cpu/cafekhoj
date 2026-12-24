# CafeKhoj — Updated Production Readiness Assessment

## Verdict

**READY FOR STAGING VERIFICATION — NOT YET APPROVED FOR PRODUCTION SIGN-OFF.**

Automated backend tests (107/107), Django deployment checks, and frontend TypeScript/Vite builds pass, and all confirmed Round 1, Round 2, and Round 3 code-level vulnerabilities have been remediated. However, production readiness requires completing the external infrastructure, migration, dependency audit, and live staging verification items below.

---

## Remaining Risks & Open Items

1. **Dependency Audits Not Yet Executed Online:** `pip-audit` and `npm audit` could not run in this offline/sandboxed environment.
2. **Shared Redis Cache (`REDIS_URL`) Not Provisioned Locally:** Without `REDIS_URL` on Render, rate limiting and progressive lockouts fall back to per-worker `LocMemCache`.
3. **Database Migrations Pending on Target PostgreSQL:** `rest_framework_simplejwt.token_blacklist` tables must be created via `python manage.py migrate --noinput`.
4. **Live Cross-Origin Cookie/CSRF Behavior Unverified in Browser:** `HttpOnly`, `Secure`, `SameSite=None` cookies and `X-CSRFToken` exchange between `https://cafekhoj.vercel.app` and `https://cafekhoj-api.onrender.com` must be tested on staging.

---

## Manual Verification Required Before Production Sign-Off

- [ ] Provision Redis on Render and set `REDIS_URL` on `cafekhoj-api`.
- [ ] Set production Render environment variables: `DEBUG=False`, 50+-char `SECRET_KEY`, `DATABASE_URL`, `ALLOWED_HOSTS=cafekhoj-api.onrender.com`, `CORS_ALLOWED_ORIGINS=https://cafekhoj.vercel.app`, `CSRF_TRUSTED_ORIGINS=https://cafekhoj.vercel.app,https://cafekhoj-api.onrender.com`, `JWT_COOKIE_SECURE=True`, `JWT_COOKIE_SAMESITE=None`, `CSRF_COOKIE_SAMESITE=None`.
- [ ] Set `DATABASE_URL` and `SECRET_KEY` in GitHub Actions repository secrets.
- [ ] Run `.github/workflows/security-checks.yml` in GitHub Actions and confirm `pip-audit` and `npm audit` pass with zero high/critical advisories.
- [ ] Apply `python manage.py migrate --noinput` to staging/production Supabase PostgreSQL.
- [ ] Perform live browser verification on staging: login, refresh rotation, logout blacklisting, CSRF rejection without `X-CSRFToken`, and CORS rejection of unauthorized origins.
