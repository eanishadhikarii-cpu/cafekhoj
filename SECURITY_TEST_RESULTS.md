# Security Test Results — 2026

## Local Checks (Current Working Tree)

| Check | Result | Command / Notes |
|---|---|---|
| Full Django backend suite | **PASS — 133 passed, 9 skipped** (142 discovered) | `backend\.venv\Scripts\python.exe manage.py test tests` (`Ran 142 tests in 76.951s — OK (skipped=9)`). The 9 skipped tests are the real-Redis integration/multi-worker tests (require `TEST_REDIS_URL`). |
| Redis limiter unit tests | **PASS — 8/8** | `tests.security.test_redis_atomic_throttling.RateLimiterUnitTests` (included in the 142-test run): rate parsing, per-user/IP keying, burst+sustained rules, bounded cluster-safe hash tags, sensitive fail-closed policy, non-sensitive default fail-closed + opt-in, `Retry-After`, reconnect after transient error. |
| Trusted proxy & IP tests | **PASS** | IPv4/IPv6 explicit CIDRs, empty default ignores headers, untrusted peers, malformed/multi-value `CF-Connecting-IP`, spoofed `X-Forwarded-For` ignored. |
| Pillow TIFF rejection test | **PASS** | `tests.test_cloudinary` rejects TIFF even with matching extension/MIME; zero `ImageMath` usage in codebase. |
| Django system check | **PASS** | `manage.py check` (`DEBUG=True`): `System check identified no issues (0 silenced).` |
| Migration consistency | **PASS** | `manage.py makemigrations --check --dry-run`: `No changes detected`. |
| Django deployment check | **PASS with 1 warning** | `manage.py check --deploy` (`DEBUG=False`, synthetic 50+ char key, postgres CI URL, explicit `ALLOWED_HOSTS`): only `security.W021` (`SECURE_HSTS_PRELOAD=False`). |
| Frontend TypeScript | **PASS** | `npx tsc --noEmit` (exit 0). |
| Frontend production build | **PASS** | `npm run build` (`vite v8.4.5`, 2141 modules, built in 3.29s after `rel="noopener noreferrer"` normalization; informational >500 kB chunk warning). |
| Backend & frontend static sweep | **PASS** | Zero unsafe SQL/eval/subprocess/template calls in backend; zero DOM XSS sinks or production source maps in frontend. |
| Local `npm audit --audit-level=high` | **NOT VERIFIED (offline)** | Failed with `getaddrinfo ENOTFOUND registry.npmjs.org`. Not counted as a pass. |
| Local `pip-audit` | **NOT EXECUTED** | `No module named pip_audit` in `backend\.venv`. |
| Local real-Redis multi-worker test | **NOT EXECUTED (skipped=9)** | Environment check found no `redis-server`, `redis-cli`, `docker`, or `podman`; `wsl --list --verbose` returned `Wsl/E_ACCESSDENIED`. Python client `redis==6.4.0` is installed in `backend\.venv`. |
| GitHub Actions `redis-throttle-tests` | **CONFIGURED — NOT YET RUN** | Commit `3e34380` contains the job (`redis:7-alpine`, `needs: backend-checks`, `TEST_REDIS_URL=redis://127.0.0.1:6379/1`, 208 lines, 0 tabs, LF). Prior PyYAML check failed only because `PyYAML` is not installed (`ModuleNotFoundError`). `actionlint`/`yamllint` are not installed. `gh auth status` reports not logged in. |
| ESLint | **NOT CONFIGURED** | No lint script in `frontend/package.json`. |

## Prior CI Evidence (Historical — Predates Current Local Edits)

- GitHub Actions run `51609857882` on upstream HEAD `9f4b54e`:
  - Backend checks/tests and frontend build passed.
  - `npm audit --audit-level=high` passed (no high/critical findings at that commit).
  - `pip-audit` failed with 1 finding: `Pillow 13.0.0` / `CVE-2026-137940`.

## Multi-Worker Concurrency Evidence

- **Status:** NOT YET COLLECTED against a live Redis server.
- **Test architecture ready to execute:**
  - Script: `backend/tests/security/test_redis_atomic_throttling.py`
  - Test: `RedisAtomicRateLimiterIntegrationTests.test_03_multi_process_independent_workers_exact_limit`
  - Workers: 10 independent OS processes (`multiprocessing.get_context('spawn')`, `ctx.Process` + `ctx.Queue`) synchronized via `ctx.Barrier(10)`
  - Configured limit: 5 requests / 30s sharing one key
  - Expected outcome: `accepted=5 rejected=5` with positive `retry_after_seconds` on every rejection
  - Also includes `test_10_all_or_nothing_multi_rule_does_not_consume_other_rule` verifying a burst-denied request does not consume sustained quota (10 real-Redis tests total).
  - Exact CI command:
    ```bash
    TEST_REDIS_URL="redis://127.0.0.1:6379/1" python manage.py test tests.security.test_redis_atomic_throttling -v 2
    ```
