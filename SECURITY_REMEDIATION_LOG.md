# Security Remediation Log — 2026

## Scope

This log separates changes made during this assessment from edits that were already present in the user's working tree. No existing user changes were reverted or overwritten. No commit, push, deploy, production data operation, or production configuration change was made.

## Assessment change

### CK-SEC-001 — Fail closed on throttle cache errors

- **Change:** `backend/core/throttling.py` now raises a bounded DRF `429` response if the cache fails while checking a configured scoped throttle.
- **Reason:** The previous exception handler returned `True`, bypassing the configured limit on cache outage.
- **Regression coverage:** Updated the outage regression test to require `429`.
- **Verification:** Targeted regression test passed; all 125 backend tests passed after the follow-up additions.
- **Operational effect:** Affected scoped endpoints temporarily reject requests while cache is unavailable. Restore shared rate-limit storage to recover normal service.

### CK-SEC-004 — Use trusted client-IP input for rate limits

- **Change:** Moved client-IP extraction into the shared throttle utility; it validates `CF-Connecting-IP` only when the socket peer matches `TRUSTED_PROXY_CIDRS`, ignores XFF, and otherwise uses the socket peer. The trusted CIDR setting defaults empty. Scoped throttles use the same helper.
- **Reason:** The old helper used the leftmost `X-Forwarded-For` value, which a caller can supply before proxy hops append their addresses.
- **Regression coverage:** Added spoofed XFF and malformed CF header tests.
- **Verification:** Targeted test and full 125-test suite passed.
- **Remaining condition:** Confirm actual Render ingress peer CIDRs and header behavior, then configure `TRUSTED_PROXY_CIDRS`. Public requests were blocked in this environment.

### CK-SEC-005 — Narrow production default hosts and origins

- **Change:** Removed the wildcard `.onrender.com` from default hosts; local CORS/CSRF origins are now included only with `DEBUG=True`.
- **Verification:** New default-list regression test passed as part of the full backend suite.
- **Remaining condition:** Explicit Render environment overrides were not inspected.

## Pre-existing user edits preserved

At assessment start, the working tree already had edits in subscription/promotion authorization, duration validation, email HTML escaping, related tests, and `backend/cafekhoj/settings.py`, plus an untracked production-readiness report. Those changes are not attributed to this assessment. The effective settings file still contains a Redis cache configuration block; the user's diff removes a separate trailing block. No edits were made to those files during this audit.

## Open actions

- Wait for and verify a patched Pillow release before changing dependency constraints.
- DRF built-in rate history uses non-atomic cache operations; decide whether gateway/Redis-script atomic enforcement is required.
- Verify Redis outage behavior, concurrent limits, forwarded client-IP behavior, and cross-origin browser auth in staging.
- Complete the production checklist before deployment approval.
