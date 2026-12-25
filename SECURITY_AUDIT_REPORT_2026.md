# CafeKhoj Security Audit Report — 2026

## Executive summary

Local review found three confirmed issues, all fixed locally: throttles failed open when cache checks errored; IP-based limits trusted caller-controlled `X-Forwarded-For`; and production defaults included local origins plus a wildcard Render host. The open medium dependency finding is Pillow CVE-2026-137940. Upload validation rejects TIFF and the application does not use `ImageMath`, limiting reachability. DRF's built-in throttle history remains non-atomic under concurrency. Public production checks were attempted but network access from this environment failed; no production behavior is verified.

## Scope and evidence

- Repository: local `main`, HEAD `9f4b54e`, with pre-existing user modifications preserved.
- Routes reviewed from `backend/cafekhoj/urls.py` and app URL modules, covering auth, cafes, reviews, business, admin API, uploads, analytics, notifications, and subscriptions.
- Reviewed existing security reports and current implementation in permissions, serializers, authentication, throttling, upload validation, settings, frontend components, and CI.
- Executed the local backend suite (SQLite test database), Django checks, TypeScript compilation, and frontend production build.
- Read-only public health/OPTIONS requests were attempted; all failed with `URLError` before an HTTP response. No authenticated or destructive production request was sent. Production services, live cookies, Redis topology, and production environment values were not verified.

## Findings summary

| ID | Severity | Finding | State |
|---|---|---|---|
| CK-SEC-001 | MEDIUM | Scoped throttles fail open during cache errors | Fixed locally; regression-tested |
| CK-SEC-002 | MEDIUM | Pillow CVE-2026-137940 remains unpatched in Pillow 13.0.0 | Open; direct exposure mitigated by TIFF rejection and no ImageMath use |
| CK-SEC-003 | INFORMATIONAL | Production controls and cross-origin authentication need live verification | Open verification item |
| CK-SEC-004 | MEDIUM | Caller-controlled forwarded IP bypassed IP-scoped limits | Fixed locally; ingress verification open |
| CK-SEC-005 | LOW | Production default host and origin lists were broader than needed | Fixed locally; effective environment values unverified |
| CK-SEC-006 | LOW | DRF throttle history is non-atomic under concurrency | Open known limitation; Redis concurrency test not run |

## Verified strengths

- Suspended users are rejected by access-token authentication and refresh validation; covered by existing tests.
- Admin endpoints use `IsAdminUser`; business and cafe operations generally scope querysets or check memberships; existing IDOR and admin security tests pass.
- Registration serializers exclude privilege fields, and public user serializers return a restricted field set.
- Upload validation limits byte size and pixel count, checks extension/MIME/content agreement and image integrity, and excludes TIFF, SVG, and other formats.
- Cookie authentication enforces CSRF for unsafe cookie-authenticated requests; production CORS is explicit by default and credentials are enabled only for configured origins.
- ORM usage is predominant; the only raw `cursor.execute()` found is a fixed database-version query in a management command.
- Production defaults now exclude local CORS/CSRF origins and the wildcard Render host suffix; explicit environment overrides remain unverified.

## Verification status

- **Source-code verified:** route and security implementation observations above.
- **Locally reproduced:** cache outage after remediation returns `429`; spoofed XFF no longer changes throttle/lockout identity; production default origin/host list tests pass.
- **Fixed and regression-tested:** CK-SEC-001, CK-SEC-004, CK-SEC-005.
- **Source-code verified, not load-tested:** CK-SEC-006; DRF's throttle uses non-atomic read/write history operations.
- **Production verified:** none. No live production activity was performed.
- **Not verified:** public health, CORS, HTTPS/header checks (network request failed before HTTP response); live Vercel-to-Render cookie/CSRF behavior; Render forwarded-IP integrity; production Redis availability and worker sharing; production migrations; runtime environment flags; real Redis concurrency behavior; and production deployment state.

## Production readiness

**NOT READY.** The dependency scan still fails on Pillow CVE-2026-137940, the public deployment was unreachable from this environment, and production settings/Redis/auth behavior remain unverified. Before deployment, use an accepted risk decision or a verified Pillow fix, complete staging header/cookie/Redis checks, and decide whether strict concurrent rate limiting is required. This is not production sign-off.
