# CafeKhoj Full QA Execution Report

## 1. Executive Summary

| Suite / Tool | Total | Passed | Failed | Skipped | Duration / Notes |
|---|---|---|---|---|---|
| **Backend (`pytest` + `coverage`)** | 180 | 169 (+3 subtests) | 0 | 11 | `135.26s` · Overall coverage **83%** (`reports/backend-test-report.html`, `reports/coverage/index.html`) |
| **Frontend Unit (`vitest`)** | 7 | 7 | 0 | 0 | `6.08s` (`reports/frontend-test-report.html`) |
| **Frontend TypeScript (`tsc --noEmit`) & Build (`vite build`)** | — | Passed | 0 | 0 | Clean production bundle (`vite v8.4.5`) |
| **Playwright E2E Journeys (`e2e/journeys.spec.ts`)** | 4 | 4 | 0 | 0 | `7.3s` (`reports/playwright-report/index.html`) |
| **Playwright Responsive Layout (`320x568` .. `1920x1080`)** | 42 | 42 | 0 | 0 | Zero horizontal overflow across 7 viewports × 6 routes |
| **Playwright WCAG 2.2 AA (`@axe-core/playwright`)** | 4 | 0 | 4 | 0 | Flagged `color-contrast` (P2) & footer `target-size` `16px < 24px` (P3) |
| **Bandit SAST (`bandit -r ... -ll`)** | — | 0 High | — | — | `3` Medium (`B310` `urlopen` scheme check on hardcoded HTTPS endpoints) |
| **Frontend Dependency Audit (`npm audit`)** | 291 pkgs | 0 vulns | 0 | 0 | Clean |
| **Backend Dependency Audit (`pip-audit`)** | — | — | 1 | — | Upstream `pillow 13.0.0` (`CVE-2026-137940`, no upstream fix available) |

*(Note: The 11 skipped backend tests are the 10 pre-existing isolated Redis integration tests skipped when `RATE_LIMIT_REDIS_URL` is unset and 1 PostgreSQL concurrent `select_for_update` sequence test skipped on SQLite.)*

## 2. Classification of Findings

- **P0 (Critical):** None found in tested application logic.
- **P1 (High):** Upstream `pillow 13.0.0` (`CVE-2026-137940`) remains unpatched on PyPI; mitigated in `core/cloudinary_service.py` via strict file-type, magic-byte, and pixel-bomb validation.
- **P2 (Medium):** `color-contrast` violations flagged by `@axe-core/playwright` on `/`, `/explore`, `/login`, and `/register`.
- **P3 (Low):** WCAG 2.5.8 `target-size` violations (`16px` height / `20.2px` neighbor offset) on compact footer links.

## 3. Detailed Sub-Reports
- Backend HTML Report: `reports/backend-test-report.html`
- Backend Coverage HTML: `reports/coverage/index.html`
- Frontend HTML Report: `reports/frontend-test-report.html`
- Playwright HTML Report: `reports/playwright-report/index.html`
- Security Report: `reports/security-test-report.md`
- Accessibility Report: `reports/accessibility-report.md`
- Performance Report: `reports/performance-report.md`
