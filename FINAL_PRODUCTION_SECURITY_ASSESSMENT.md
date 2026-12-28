# Final Production Security Assessment — CafeKhoj

## Decision

**NOT READY for production sign-off.**

An atomic Redis Lua sliding-window rate limiter (`RedisAtomicRateLimiter`) and an isolated GitHub Actions `redis:7-alpine` multi-worker verification job have now been implemented locally. However, production approval remains blocked until:

1. The new multi-process Redis concurrency suite executes and passes against a real Redis server in CI (and staging).
2. Monitor Pillow for the official release tag containing PR `#10641` / commit `f1d7ae17507a9131ee5f7599dd045a6ef4d40e08` (targeting `13.1.0`, currently unreleased on PyPI where `13.0.0` is latest stable) and upgrade once published, then verify with `pip-audit` on the release commit.
3. Staging verification completes (HTTPS, headers, CORS, cookies, CSRF, Redis, migrations, file uploads, and Render ingress peer CIDRs for `TRUSTED_PROXY_CIDRS`).

## Remediation Status Matrix

| Control / Item | Implemented | Locally Tested | Tested Against Redis | Verified Across Workers | Verified in Staging | Verified in Production |
|---|---|---|---|---|---|---|
| Atomic Redis Lua rate limiter (`RedisAtomicRateLimiter`) | YES | YES (8 unit tests) | NO (CI job added) | NO (CI job added) | NO | NO |
| Fail-closed outage policy (sensitive scopes) | YES | YES | NO (CI job added) | NO | NO | NO |
| Non-sensitive scope outage policy (fail-closed default, opt-in) | YES | YES | NO | NO | NO | NO |
| Burst + sustained atomic multi-rule support | YES | YES (unit) | NO (CI job added) | NO | NO | NO |
| Per-user & per-IP keying + `Retry-After` | YES | YES (unit) | NO (CI job added) | NO | NO | NO |
| Bounded key growth (`ZREMRANGEBYSCORE` + `PEXPIRE`) | YES | YES (code/hash tag) | NO (CI job added) | NO | NO | NO |
| Trusted proxy CIDR validation (`TRUSTED_PROXY_CIDRS`) | YES | YES (IPv4/IPv6/XFF) | N/A | N/A | NO | NO |
| Pillow TIFF rejection & zero `ImageMath` usage | YES | YES | N/A | N/A | NO | NO |
| Pillow upgrade (CVE-2026-137940) | NO (no published fix) | NO | N/A | N/A | NO | NO |
| Staging & production HTTP checks | N/A | N/A | N/A | N/A | NO | NO |

## Findings

| Severity | Open | Mitigated / Implemented (Unverified in CI/Staging) | Notes |
|---|---:|---:|---|
| Critical | 0 | 0 | None |
| High | 0 | 0 | None |
| Medium | 1 | 0 | CK-SEC-002: Pillow 13.0.0 / CVE-2026-137940 (fix merged upstream in PR `#10641` / commit `f1d7ae17507a9131ee5f7599dd045a6ef4d40e08`; `13.1.0` is still unreleased on PyPI) |
| Low | 0 | 1 | CK-SEC-006: Redis atomic Lua rate limiter implemented; awaiting real-Redis multi-worker CI/staging run |
| Informational | 1 | 0 | CK-SEC-003: Staging/production state and Render ingress CIDRs remain NOT VERIFIED |

## Evidence Summary

- **Repository / Commit Status:**
  - Local `HEAD` and tracking ref `origin/main` are both at **`3e3438073eaa3b0d5d92901942757881e14d855d`** (`2026-12-25 19:46:07 +0545`, commit message `commit`), which includes all 24 security remediation files (parent: `9f4b54e`).
  - Current local branch: **`security/final-production-readiness-2026-12-25`** (base commit **`3e3438073eaa3b0d5d92901942757881e14d855d`**, matching `origin/main` / parent `9f4b54e`), containing all 24 security remediation files plus 7 uncommitted working-tree refinements.
- **Workflow Validation (`.github/workflows/security-checks.yml`):**
  - Earlier Python validation exited 1 solely due to missing `PyYAML` (`ModuleNotFoundError: No module named 'yaml'`), not a YAML syntax error. `actionlint`, `yamllint`, and `ruamel.yaml` are not installed locally.
  - Structural verification passed: 208 lines, zero tabs, LF line endings, all 5 jobs present (`backend-checks`, `backend-tests`, `redis-throttle-tests`, `backend-dependency-audit`, `frontend-checks`), `redis:7-alpine` service with `redis-cli ping` health check, `TEST_REDIS_URL="redis://127.0.0.1:6379/1"`.
- **Static Backend & Frontend Security Sweep:**
  - Backend: zero occurrences of `mark_safe`, `format_html`, `.raw(`, `.extra(`, `cursor.execute`, `eval(`, `exec(`, `pickle`, `yaml.load`, `subprocess`, `shell=True`, `os.system`, or `verify=False` across `backend/*/*.py`. `SecurityHeadersMiddleware` sets CSP (`default-src 'self'`, `script-src 'self'`, `frame-ancestors 'none'`, `base-uri 'self'`, `form-action 'self'`), `Permissions-Policy`, and `Referrer-Policy`.
  - Frontend: zero occurrences of `dangerouslySetInnerHTML`, `innerHTML`, `outerHTML`, `document.write`, `eval(`, or `new Function` across `frontend/src/`. `vite.config.ts` does not emit production source maps. Legacy `localStorage` JWT keys are actively cleared (auth uses `HttpOnly` cookies). Normalized two `rel="noreferrer"` links to `rel="noopener noreferrer"` (`CafeDetailPage.tsx`, `CafeMap.tsx`).

- Local backend test suite: **`Ran 142 tests in 76.951s — OK (skipped=9)`** (133 passed, 9 real-Redis integration tests skipped because `TEST_REDIS_URL` is unset).
- Django `check`: **0 issues (0 silenced)**.
- Migration consistency (`makemigrations --check --dry-run`): **No changes detected**.
- Django `check --deploy`: **1 warning** (`security.W021`: `SECURE_HSTS_PRELOAD=False`, intentional pending domain-wide HTTPS decision).
- Frontend: `npx tsc --noEmit` and `npm run build` **passed** (`dist/` built in 3.29s after `rel="noopener noreferrer"` normalization; Vite large-chunk warning informational).
- Dependency audits: Local `npm audit` failed with `ENOTFOUND registry.npmjs.org`; `pip-audit` is not installed in `backend/.venv`. Prior GitHub Actions run `51609857882` on `9f4b54e` predates current uncommitted edits.
- Render ingress documentation verified: Render terminates traffic at a Cloudflare-backed edge and internal load balancers; it does not publish static internal ingress CIDRs. `TRUSTED_PROXY_CIDRS` remains **empty by default** until the actual peer ranges are verified in staging.
- Pillow CVE-2026-137940 advisory verified (NVD / GHSA-rr9w-vmjp-9cg9): CWE-190 integer overflow in `ImageMath` `DIV_I`/`MOD_I` (`INT32_MIN / -1`), CVSS v4.0 5.7 (Medium), affects `Pillow <= 13.0.0`. Upstream fix commit `f1d7ae17507a9131ee5f7599dd045a6ef4d40e08` (PR `#10641`) targets `13.1.0`, which is currently unreleased (`13.1.0.dev0`) on PyPI (`13.0.0` is the latest published stable release). **Do not blindly pin `Pillow>=13.1.0`.** CafeKhoj rejects TIFF and does not use `ImageMath` (compensating control only — not a patch).
- GitHub CLI (`gh`) is installed but not authenticated (`gh auth status`: not logged in); workflow `.github/workflows/security-checks.yml` was not executed remotely and no commits/pushes were performed.
- Security review fixes applied during validation:
  1. `RedisAtomicRateLimiter.__init__` strips `{`/`}` from `key_prefix` to guarantee Redis Cluster hash-tag integrity.
  2. `CafeKhojScopedRateThrottle.allow_request` re-raises `Throttled` directly in the local fallback branch.
  3. `test_03_multi_process_independent_workers_exact_limit` refactored from `Pool.map` to `ctx.Process` + `ctx.Queue` + `ctx.Barrier` for reliable cross-platform `spawn` behavior.
  4. Added `test_10_all_or_nothing_multi_rule_does_not_consume_other_rule`.

## Required Before Deployment

1. Run `.github/workflows/security-checks.yml` on the release commit and verify the new `redis-throttle-tests` job passes all 10 real-Redis tests (including 10-process barrier test at limit=5 -> 5 accepted / 5 rejected).
2. Track the official Pillow release tag containing commit `f1d7ae17507a9131ee5f7599dd045a6ef4d40e08` (PR `#10641`, targeting `13.1.0`). Once published on PyPI, upgrade Pillow, rerun the full test suite and `pip-audit` in CI, and confirm zero unresolved Pillow findings. Do not suppress the advisory.
3. Run `npm audit` in CI and archive the JSON report.
4. Execute `STAGING_VERIFICATION_RESULTS.md` against staging with synthetic accounts only, confirm actual Render ingress peer CIDRs before setting `TRUSTED_PROXY_CIDRS`, and complete `FINAL_DEPLOYMENT_CHECKLIST.md`.

No commits, pushes, merges, deployments, or production data/configuration changes were made.
