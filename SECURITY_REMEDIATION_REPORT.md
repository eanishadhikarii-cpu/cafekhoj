# CafeKhoj — Security Remediation Report

## 1. Code & Configuration Remediations

| Component | Vulnerability / Issue | Severity | Fix Implemented | Files Changed |
|-----------|----------------------|----------|-----------------|---------------|
| Frontend Dependencies | 7 npm advisories (`cross-spawn` Critical, `react-router` High, `vite`/`esbuild`/`postcss-selector-parser`/`semver` Moderate) | Critical / High | Ran `npm audit fix`, upgraded `react-router-dom` (`^7.18.8`), `vite` (`^8.4.5`), `@vitejs/plugin-react` (`^5.2.0`), updated `manualChunks` in `vite.config.ts` for Rolldown compatibility. `npm audit` now reports `0` vulnerabilities. | `frontend/package.json`, `frontend/package-lock.json`, `frontend/vite.config.ts` |
| JWT Account Status & Refresh | Suspended/inactive accounts & unthrottled refresh endpoint | Medium | Enforced `is_active` and `is_suspended` checks in `PasswordVersionJWTAuthentication` and `PasswordAwareTokenRefreshSerializer`; `CookieTokenRefreshView` returns `401` + clears cookies and enforces `30/min` `token_refresh` throttle. | `backend/core/authentication.py`, `backend/core/token_serializers.py`, `backend/core/views.py`, `backend/cafekhoj/settings.py` |
| PR Merge Recovery | 5 merge conflicts between `security/staging-hardening-2026-12-24` and `main` (`e10bd00`) | Operational | Merged `main` cleanly into `security/staging-hardening-2026-12-24` preserving all Round 1–3 fixes, subscription features, and CI/Redis configs. | `.github/workflows/security-checks.yml`, `backend/cafekhoj/settings.py`, `backend/core/authentication.py`, `backend/core/token_serializers.py`, `backend/core/urls.py` |
| CI/CD Security Workflow | Combined jobs without artifact reports | Low | Separated `.github/workflows/security-checks.yml` into `backend-checks`, `backend-tests` (`needs: backend-checks`), `backend-dependency-audit` (with `pip-audit-report` artifact), and `frontend-checks` (with `npm-audit-report` artifact), preserving failure visibility. | `.github/workflows/security-checks.yml` |

---

## 2. Unresolved Python Dependency Advisory (`CVE-2026-137940`)

- **Package:** `pillow 13.0.0` (latest on PyPI, no patched version available).
- **Mitigation:** CafeKhoj does not use `PIL.ImageMath` and rejects TIFF files (`JPEG`/`PNG`/`WEBP` only, `<= 5 MB`, `MAX_IMAGE_PIXELS = 25_000_000`).
- **Status:** Open and intentionally visible in `pip-audit` CI job until upstream Pillow publishes a patched release.
