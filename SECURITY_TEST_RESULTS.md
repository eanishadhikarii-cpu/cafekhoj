# CafeKhoj — Security & Regression Test Results

## Summary

All automated backend tests, Django system/deployment checks, and frontend TypeScript/production build checks were executed **after** all Round 3 code changes.

| Check | Command | Total | Passed | Failed | Errors | Skipped | Status |
|-------|---------|-------|--------|--------|--------|---------|--------|
| Complete Backend & Security Test Suite | `python backend/manage.py test tests` | 107 | 107 | 0 | 0 | 0 | **PASS** |
| Django System Check | `python backend/manage.py check` | — | — | 0 | 0 | — | **PASS** |
| Django Deployment Check | `DEBUG=False SECRET_KEY=... DATABASE_URL=... python backend/manage.py check --deploy` | — | — | 0 | 1 intentional `W021` warning | — | **PASS** |
| Frontend TypeScript Check | `cd frontend; npx tsc --noEmit` | — | — | 0 | 0 | — | **PASS** |
| Frontend Production Build | `cd frontend; npm run build` | — | — | 0 | 0 | — | **PASS** |
| `npm audit` | `cd frontend; npm audit` | — | — | — | — | — | **BLOCKED** (offline sandbox: `ENOTFOUND registry.npmjs.org`) |
| `pip-audit` | `python -m pip_audit --version` | — | — | — | — | — | **NOT EXECUTED** (`No module named pip_audit`) |
| `npm run lint` | — | — | — | — | — | — | **NOT EXECUTED** (no `lint` script in `frontend/package.json`) |

## Security Test Modules Included (45 Dedicated Security Tests + 62 Functional/E2E Tests)
- `backend/tests/security/test_login_security.py` (3 tests)
- `backend/tests/security/test_otp_security.py` (5 tests)
- `backend/tests/security/test_menu_authorization.py` (4 tests)
- `backend/tests/security/test_promotion_authorization.py` (5 tests)
- `backend/tests/security/test_device_security.py` (4 tests)
- `backend/tests/security/test_analytics_security.py` (4 tests)
- `backend/tests/security/test_sql_injection.py` (2 tests)
- `backend/tests/security/test_xss.py` (1 test)
- `backend/tests/security/test_file_upload_security.py` (2 tests)
- `backend/tests/security/test_admin_access_control.py` (2 tests)
- `backend/tests/security/test_second_round_penetration.py` (7 tests)
- `backend/tests/security/test_third_round_penetration.py` (6 tests)
