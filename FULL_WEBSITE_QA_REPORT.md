# CafeKhoj Full Website QA Report

This document summarizes the end-to-end automated QA framework implemented and executed for **CafeKhoj**.

## 1. Testing Architecture Implemented

- **Backend (`backend/`):**
  - `backend/pytest.ini`, `backend/requirements-dev.txt`, `backend/tests/conftest.py`, `backend/tests/factories.py` (Factory Boy factories for users, locations, categories, facilities, cafes, menu items, reviews, subscription plans, subscriptions, payments, notifications, promotions, and memberships).
  - `backend/tests/test_comprehensive_qa.py` covering Cafe ID `CK-000001` format/immutability/no-reuse, DB unique constraints, discovery/search/filtering/query-count bounds, review lifecycle & owner reply entitlements, business dashboard authorization, and admin-only payment verification.
  - `backend/tests/security/test_anti_bot_and_bruteforce.py` (25 tests) plus existing Round 1–3 security, JWT, OTP, SQLi, XSS, Cloudinary, and subscription suites.
- **Frontend (`frontend/`):**
  - `frontend/vitest.config.ts`, `frontend/src/test/setup.ts`, `frontend/src/test/TurnstileWidget.test.tsx`, `frontend/src/test/AuthPages.test.tsx`, `frontend/src/test/CafeCard.test.tsx`.
- **End-to-End, Responsive & Accessibility (`frontend/e2e/`):**
  - `frontend/playwright.config.ts`, `frontend/e2e/journeys.spec.ts`, `frontend/e2e/responsive_and_a11y.spec.ts` (7 viewports from `320×568` to `1920×1080` + `@axe-core/playwright` WCAG 2.2 AA).
- **Performance (`tests/performance/`):**
  - `tests/performance/k6_load_test.js` and `tests/performance/locustfile.py`.
- **CI/CD (`.github/workflows/tests.yml`):**
  - 5-job pipeline (`backend`, `frontend`, `security`, `end-to-end`, `report`) with caching, coverage/HTML artifact uploads, and failure gating.

## 2. Verification Status Breakdown

### Features Tested & Passed
- **Backend Unit, API, Subscription, Auth, & Security Suites:** **169 passed, 3 subtests passed, 0 failed** (`83%` overall statement coverage; `100%` on `core/authentication.py`, `core/token_serializers.py`, `core/middleware.py`, `business/serializers.py`; `94%` `business/models.py`; `92%` `cafes/models.py`; `91%` `core/models.py`).
- **Frontend Unit & Component Tests (`vitest`):** **7 / 7 passed**.
- **TypeScript (`tsc --noEmit`) & Production Build (`vite build`):** **Passed**.
- **Playwright E2E Journeys (`e2e/journeys.spec.ts`):** **4 / 4 passed** (public discovery + `/map`, business plans visibility, admin/business route gating, safe invalid-login error handling).
- **Playwright Responsive Overflow Checks:** **42 / 42 passed** across `320×568`, `375×812`, `390×844`, `768×1024`, `1024×768`, `1366×768`, and `1920×1080`.
- **Frontend `npm audit`:** **0 vulnerabilities**.

### Features Tested & Failed / Flagged
- **WCAG 2.2 AA Accessibility (`@axe-core/playwright`):** Flagged `color-contrast` (P2) and compact footer link `target-size` (`16px` height < `24px`, P3) on `/`, `/explore`, `/login`, and `/register`.
- **Backend `pip-audit`:** Flagged upstream `pillow 13.0.0` (`CVE-2026-137940`, no patched release available yet on PyPI).
- **Bandit SAST:** Flagged `3` Medium `B310` `urllib.request.urlopen` scheme advisories on hardcoded `https://` URLs (`0` High).

### Tests Skipped / Blocked / Not Yet Executed
- **11 Skipped Backend Tests:** `10` isolated Redis atomic throttling tests (skipped locally when `RATE_LIMIT_REDIS_URL` is unset; executed in CI Redis service job) and `1` concurrent `CafeIdSequence` thread test (skipped on SQLite because SQLite does not support multi-thread `select_for_update`; targets PostgreSQL).
- **Load Testing (`k6` / `locust`) & Live Staging/Production Payment Gateways:** Load scripts are authored in `tests/performance/`, not executed against live production or locally because `k6`/`locust` binaries are not installed in this environment. Real payment gateways are not invoked in automated tests.

## 3. Generated Report Artifacts
- `reports/full-qa-report.md`
- `reports/backend-test-report.html`
- `reports/coverage/index.html`
- `reports/frontend-test-report.html`
- `reports/playwright-report/index.html`
- `reports/security-test-report.md`
- `reports/accessibility-report.md`
- `reports/performance-report.md`
