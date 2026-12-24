# CafeKhoj — Security & Regression Test Results

## Automated Execution Summary (Post-Merge-Resolution & Dependency Upgrades)

| Check | Command | Total | Passed | Failed | Errors | Skipped | Status |
|-------|---------|-------|--------|--------|--------|---------|--------|
| Complete Backend & Security Test Suite | `python backend/manage.py test tests` | 114 | 114 | 0 | 0 | 0 | **PASS** |
| Django System Check | `python backend/manage.py check` | — | — | 0 | 0 | — | **PASS** |
| Django Deployment Check | `DEBUG=False SECRET_KEY=... DATABASE_URL=... python backend/manage.py check --deploy` | — | — | 0 | 1 intentional `W021` warning | — | **PASS** |
| Frontend Clean Install | `cd frontend; npm ci` | — | — | 0 | 0 | — | **PASS** |
| Frontend Dependency Audit | `cd frontend; npm audit` | 220 pkgs | 0 vulns | 0 | 0 | — | **PASS** |
| Frontend TypeScript & Vite 8 Build | `cd frontend; npx tsc --noEmit; npm run build` | — | — | 0 | 0 | — | **PASS** |
| Python Dependency Audit | `python -m pip_audit -r backend/requirements.txt` | — | — | 1 (`CVE-2026-137940`) | 0 | — | **FAIL (Unresolved Pillow CVE)** |

## Included Security Test Suites
- `tests/test_jwt_hardening.py` (4 tests)
- `tests/security/test_login_security.py` (3 tests)
- `tests/security/test_otp_security.py` (5 tests)
- `tests/security/test_menu_authorization.py` (4 tests)
- `tests/security/test_promotion_authorization.py` (5 tests)
- `tests/security/test_device_security.py` (4 tests)
- `tests/security/test_analytics_security.py` (4 tests)
- `tests/security/test_sql_injection.py` (2 tests)
- `tests/security/test_xss.py` (1 test)
- `tests/security/test_file_upload_security.py` (2 tests)
- `tests/security/test_admin_access_control.py` (2 tests)
- `tests/security/test_second_round_penetration.py` (7 tests)
- `tests/security/test_third_round_penetration.py` (6 tests)
- `tests/security/test_final_remediation.py` (3 tests)
