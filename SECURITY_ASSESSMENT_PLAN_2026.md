# CafeKhoj Security Assessment Plan — 2026

## Scope and guardrails

- Assess the checked-out `main` tree locally. The initial scope excluded production probes; the follow-up request authorized low-impact read-only health/OPTIONS checks. No authenticated/destructive requests, real accounts, customer data access, configuration changes, or deployment were used.
- Preserve the user's pre-existing working-tree changes. At start, these covered `backend/business/entitlements.py`, `backend/business/views.py`, `backend/cafekhoj/settings.py`, `backend/core/email.py`, three backend test files, and an untracked `PRODUCTION_READINESS_REPORT.md`.
- Use repository source, synthetic local test fixtures, Django checks/tests, frontend type/build checks, and dependency scanners where available.
- Keep source-verified, locally reproduced, remediated-and-regression-tested, and production-verified claims distinct.

## Work plan

1. Inventory branch, commits, working tree, reports, routes, auth, permissions, serializers, storage, frontend sinks, headers, CI, and dependencies.
2. Review object authorization and role boundaries across cafe, review, subscription, upload, analytics, notification, and admin routes. Run existing regression suites and add tests only for confirmed gaps.
3. Review JWT, suspension, CSRF, and rate limits. A confirmed cache outage currently causes scoped throttles to allow traffic. Implement a bounded fail-closed `429` fallback and regression coverage; this can temporarily restrict a throttled endpoint while Redis is unavailable.
4. Review SQL/XSS, upload validation, settings, deployment configuration, and dependency advisories without contacting production.
5. Run requested local backend/frontend checks and scanners that are available. Record skipped checks and reasons.
6. Produce the requested audit, findings, remediation, test-results, and production-checklist documents; review the final diff and ensure no secrets or production changes were introduced.

## Initial verified observations

- Branch: `main`, tracking `origin/main`; HEAD `9f4b54e` (2026-12-24). No local security branches are present.
- Existing reports are historical and internally inconsistent about branch, counts, and current state; revalidate them against source and current tests.
- The user's working changes are not part of the baseline audit and must be preserved.
- `CafeKhojScopedRateThrottle.allow_request()` catches cache errors and returns `True`, bypassing configured limits during a cache outage.
- The current settings file still has a Redis cache configuration block; the user's diff removes a separate lower block, so review the effective configuration and the user's intended change without reverting it.
- Production services and infrastructure are outside the local verification boundary.

## Follow-up revalidation

- Current full backend suite: 125 tests passed after the local remediation edits.
- GitHub Actions for the checked-out commit: frontend audit at high threshold, frontend build, backend checks, and backend tests passed; pip-audit failed on one Pillow CVE.
- Read-only public health and CORS OPTIONS requests failed before HTTP response with `URLError`; production remains unverified.
- Additional local fixes: client-IP identity now requires an explicitly configured trusted proxy CIDR; production defaults exclude local CORS/CSRF origins and wildcard Render hosts.
- Additional residual: DRF throttle cache history is non-atomic under concurrency; exact Redis multi-worker enforcement was not verified.
- No Redis server, Python redis/fakeredis client, or configured Redis URL is available locally; an atomic Redis limiter was not implemented without an integration test environment.
