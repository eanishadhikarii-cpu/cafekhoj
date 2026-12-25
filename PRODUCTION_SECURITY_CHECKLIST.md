# Production Security Checklist

Complete these items in staging or the production control plane before security sign-off. Do not use real customer data for security testing.

- [ ] Run current `npm audit` and `pip-audit` in network-enabled CI against the release commit; preserve full reports and resolve or formally accept advisories. The latest checked CI run passed npm's high threshold and failed pip-audit for Pillow CVE-2026-137940.
- [ ] Check upstream Pillow advisory status; confirm installed Pillow version and verify a fixed release before upgrading.
- [ ] Confirm `DEBUG=False`, strong secret configuration, HTTPS redirect/proxy behavior, secure session/CSRF/JWT cookies, and HSTS values without exposing secret values.
- [ ] Confirm CORS origins are exact approved frontend origins; verify credentials and CSRF behavior in a real browser using synthetic accounts.
- [ ] Confirm Redis is configured, reachable, and shared across all backend workers; deliberately test a staging cache outage and observe bounded `429` responses.
- [ ] Confirm Render ingress supplies a trustworthy `CF-Connecting-IP` value; verify caller-supplied XFF cannot change the rate-limit identity.
- [ ] Decide whether DRF's documented non-atomic throttle history is sufficient; use an atomic gateway/Redis limiter for strict concurrent enforcement.
- [ ] Verify rate limits on login, registration, OTP, password reset, refresh, upload, review, search, and analytics endpoints using synthetic accounts and controlled request counts.
- [ ] Confirm JWT blacklist and other required migrations are applied to the intended database only after normal change controls and backup procedures.
- [ ] Run the current backend suite, Django checks, migration consistency check, frontend type check, and production build against the release candidate.
- [ ] Verify object authorization and role boundaries in staging with two synthetic owners, staff, a regular user, and a platform administrator.
- [ ] Confirm security headers, upload restrictions, alerting, and operational logs without recording passwords, tokens, or API keys.
- [ ] Review the final source diff and deployment configuration; confirm no secrets or unintended production changes are present.
- [ ] Record build, scan, staging, and deployment evidence. Production verification must be marked separately from source-code review.
