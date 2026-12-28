# CafeKhoj Security Test Report

## 1. Automated Security Regression Suites
- `tests/security/` executed via `pytest` covers:
  - Admin access control & privilege escalation (`test_admin_access_control.py`)
  - Analytics payload & rate-limit security (`test_analytics_security.py`)
  - Anti-bot Cloudflare Turnstile & brute-force lockouts (`test_anti_bot_and_bruteforce.py` — 25 tests)
  - Operator single-device session enforcement (`test_device_security.py`)
  - Cloudinary image & SVG/MIME spoofing validation (`test_file_upload_security.py`)
  - JWT suspension, refresh throttling & duration validation (`test_final_remediation.py`)
  - Login brute-force & cookie security (`test_login_security.py`)
  - Menu & promotion object-level authorization (`test_menu_authorization.py`, `test_promotion_authorization.py`)
  - OTP brute-force & resend limits (`test_otp_security.py`)
  - SQL injection & XSS regression tests (`test_sql_injection.py`, `test_xss.py`)
  - Second & third-round penetration tests (`test_second_round_penetration.py`, `test_third_round_penetration.py`)

## 2. Static Analysis (Bandit)
- **Command:** `bandit -r backend/core backend/cafes backend/reviews backend/business -ll`
- **Result:** `0` High severity issues; `3` Medium severity `B310` (`urllib.request.urlopen` scheme audit) advisories on hardcoded `https://` URLs in `backend/business/security/turnstile.py` and `backend/cafes/google_places.py`.

## 3. Dependency Vulnerability Audits
- **Frontend (`npm audit`):** `0` vulnerabilities across 291 packages.
- **Backend (`pip-audit -r backend/requirements.txt`):** `1` known upstream vulnerability: `pillow 13.0.0` (`CVE-2026-137940`, no upstream fix version published yet). Mitigated in CafeKhoj by strict file-extension, MIME, magic-byte, pixel-bomb, and non-raster rejection checks before Cloudinary upload.
