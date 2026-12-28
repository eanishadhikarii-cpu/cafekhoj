# Final Deployment Checklist

Deployment remains **BLOCKED (NOT READY)** until every required item below has verified evidence.

## Code & Dependencies

- [ ] Track official Pillow release tag containing PR `#10641` / commit `f1d7ae17507a9131ee5f7599dd045a6ef4d40e08` (currently unreleased `13.1.0.dev0`; do NOT pin `Pillow>=13.1.0` before PyPI publication). Upgrade once published to remediate **CVE-2026-137940** (GHSA-rr9w-vmjp-9cg9).
- [ ] Run `pip-audit -r backend/requirements.txt` in CI on the exact release commit and confirm zero unresolved high/medium findings (or document formal risk acceptance).
- [ ] Run `npm audit` in CI on the exact release commit and archive the full JSON report.
- [x] Implement atomic Redis Lua sliding-window rate limiter (`RedisAtomicRateLimiter`) with server-side `TIME`, burst+sustained rules, per-user/IP keying, `Retry-After`, bounded TTLs, timeouts, reconnect, and fail-closed defaults.
- [x] Add isolated `redis:7-alpine` CI job (`redis-throttle-tests`) to `.github/workflows/security-checks.yml`.
- [ ] Authenticate GitHub CLI (`gh auth login`), run `gh workflow run security-checks.yml --ref security/final-production-readiness-2026-12-25`, and archive run ID, Redis version, and test artifacts.
- [x] Confirm local backend suite passes (`142` in full run: `133 passed, 9 skipped`; plus new `test_10_all_or_nothing_multi_rule_does_not_consume_other_rule` bringing Redis integration tests to `10`).
- [x] Confirm Django `check` (0 issues), `makemigrations --check --dry-run` (no changes), and `check --deploy` (only intentional `security.W021` warning).
- [x] Confirm frontend `npx tsc --noEmit` and `npm run build` pass.
- [ ] Review full `git diff` and untracked files before committing through normal release workflow.

## Staging & Ingress Verification

- [ ] Verify HTTPS, security headers, CORS (allowed vs unlisted origins), and safe error responses.
- [ ] Verify auth cookies (`Secure`, `HttpOnly`, `SameSite=None`), login/refresh/logout, and CSRF using synthetic accounts only.
- [ ] Verify `REDIS_URL` connectivity across all Render web workers; test healthy throttling, `Retry-After`, and fail-closed 429 during a controlled staging Redis outage.
- [ ] Identify actual Render ingress peer IP/CIDRs observed in staging before configuring `TRUSTED_PROXY_CIDRS`; keep it empty until verified.
- [ ] Verify `X-Forwarded-For` spoofing is ignored and malformed/multi-value `CF-Connecting-IP` safely falls back to `REMOTE_ADDR`.
- [ ] Confirm PostgreSQL connectivity, SSL (`sslmode=require`), and applied migrations via approved read-only checks.
- [ ] Verify synthetic image uploads (JPEG/PNG/WEBP accepted, TIFF rejected).
- [ ] Confirm `DEBUG=False`, strong `SECRET_KEY`, exact `ALLOWED_HOSTS`, CORS/CSRF origin lists without exposing secret values.

## Release Control

- [ ] Keep production secrets, customer data, and production databases untouched during verification.
- [ ] Record CI run IDs, Redis evidence, dependency audit artifacts, and staging sign-off.
- [ ] Obtain normal release approval before deploying.
