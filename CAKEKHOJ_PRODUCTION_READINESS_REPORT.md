# CafeKhoj Production Readiness Report

**Date:** 2026-12-04  
**Project:** CafeKhoj (`https://cafekhoj.vercel.app/` & `https://cafekhoj-api.onrender.com/`)  
**Target Market:** Nepal (Birtamode, Damak, Jhapa)  

---

## Status Legend
- **PASS** = Tested and working.
- **FIXED** = Problem discovered and successfully corrected and retested.
- **FAIL** = Still broken.
- **BLOCKED** = Could not test because of missing access, credentials, or external dependency.
- **NOT TESTED** = Not verified.

---

## 1. Project Architecture
- **Frontend (`frontend/`):** React 18.3, TypeScript 5.4, Vite 5.4, Tailwind CSS 3.4, React Router v6, Leaflet (`leaflet` + `react-leaflet`), Lucide Icons, and lazy-loaded Three.js (`@react-three/fiber` + `@react-three/drei` for `CoffeeHero3D`, gated to `>= 768px` and `prefers-reduced-motion: no-preference`). Hosted on **Vercel** (`vercel.json` SPA rewrite).
- **Backend (`backend/`):** Python Django 5/6, Django REST Framework, `djangorestframework-simplejwt` (`PasswordVersionJWTAuthentication`), `django-cors-headers`, `django-filter`, `WhiteNoise`, `Gunicorn`. Hosted on **Render**.
- **Database:** **Supabase PostgreSQL** (configured via `DATABASE_URL` in `backend/cafekhoj/settings.py` with SSL enforcement and PgBouncer transaction-pooler support on port `6543`; SQLite is used only in local `DEBUG=True` / `test` runs).

---

## 2. All Pages Inspected
- `/` (`HomePage`) — **PASS** (UI/layout); **FIXED** (error state, parallel fetch, title); **BLOCKED** (live API data until Render is fixed/redeployed)
- `/explore` (`ExplorePage`) — **PASS** (UI/filters); **FIXED** (error state + retry, mobile touch targets); **BLOCKED** (live API data)
- `/map` (`MapPage`) — **PASS** (Leaflet tiles & zoom controls)
- `/cafes/:slug` (`CafeDetailPage`) — **FIXED** (distinguish network/server errors from 404, dynamic SEO title/meta + `CafeOrCoffeeShop` JSON-LD, backend numeric ID + slug lookup); **BLOCKED** (live DB cafe data)
- `/categories/:category` (`CategoryPage`) — **PASS** (route & layout); **BLOCKED** (live API data)
- `/collections` & `/collections/:slug` (`CollectionsPage`) — **PASS** (route & layout); **BLOCKED** (live API data)
- `/locations/:city` (`LocationPage`) — **PASS** (route & layout); **BLOCKED** (live API data)
- `/login`, `/register`, `/forgot-password`, `/verify-email` (`AuthPages`) — **FIXED** (`htmlFor`/`id` label association, `min-h-[44px]` touch targets); **BLOCKED** (live auth until Render DB & CORS deployment are updated)
- `/about`, `/contact`, `/privacy`, `/terms` (`StaticPages`) — **PASS**
- `/business`, `/business/claim`, `/business/dashboard`, `/business/promotions`, `/business/billing` — **PASS** (landing/routes inspected; live authenticated flows **BLOCKED** by Render DB/CORS)
- `/admin` (`AdminDashboardPage`) — **NOT TESTED** live (requires live DB + admin credentials; backend admin endpoints verified via automated tests: **PASS**)

---

## 3. All Features Tested
- **Logo & Header Navigation, City Switcher (`Birtamode` / `Damak`), Search Modal:** **PASS**
- **Cafe Discovery, Filtering, Sorting, Map View:** **FIXED** (code/error handling/API client); **BLOCKED** on live site due to Render DB/CORS
- **Cafe Details (Name, Address, Facilities, Hours, Reviews):** **FIXED** (slug/ID lookup + error handling + JSON-LD); **BLOCKED** on live site
- **Authentication (`POST /api/v1/auth/login/`, Registration, OTP, Password Reset, Profile `PATCH /auth/me/`):** **FIXED** (duplicate email 400 validation, `email`/`username` read-only on `PATCH /auth/me/`, API client CORS headers); **PASS** in backend test suite (41/41); **BLOCKED** on live Render instance
- **Admin Endpoints & Authorization (`IsAdminUser`):** **PASS** in backend test suite

---

## 4. Manual Testing Results (Live Site: `https://cafekhoj.vercel.app/`)
- **Homepage & Discovery:** Static UI, header, city dropdown (`Birtamode` / `Damak`), search modal, Leaflet map tiles, and footer links all rendered and navigated properly.
- **Root Failure Observed Live:**
  1. Every API call from `https://cafekhoj.vercel.app/` failed with `TypeError: Failed to fetch` due to CORS preflight rejection:  
     `Request header field x-device-id is not allowed by Access-Control-Allow-Headers in preflight response.`
  2. Live `OPTIONS https://cafekhoj-api.onrender.com/api/v1/cafes/` returned `access-control-allow-headers: accept, authorization, content-type, user-agent, x-csrftoken, x-requested-with` (missing `x-device-id` and `x-device-name` because Render is running an older commit).
  3. Live `GET https://cafekhoj-api.onrender.com/api/v1/health/` returned `503 Service Unavailable` with a Supabase connection error:  
     `FATAL: (ENOTFOUND) tenant/user postgres.tdjgckzsgkzeieklhwod not found` on `aws-0-ap-south-1.pooler.supabase.com:5432`.

---

## 5. Mobile Responsiveness Results
Tested live at **375×812** and **320×568**, plus layout audit:
- **Horizontal Scrolling / Overflow:** **PASS** (`scrollWidth <= innerWidth`, no overflowing elements on `/`, `/explore`, `/login` at 375×812 and 320×568).
- **Mobile Drawer Menu:** **FIXED** (added `pb-8` bottom padding so action buttons do not sit flush against the bottom edge at 320×568).
- **Touch Target Sizes (`< 44×44px`):** **FIXED** on Navbar (`Search` and `Saved Cafes` buttons raised from `38×38px` to `44×44px`), `ExplorePage` action buttons (`Nearest to Me`, `Map View`, `Reset All Filters`), `LoginPage` inputs/buttons (`min-h-[44px]`), and `Footer` links (`py-1`).

---

## 6. Bugs Discovered & 7. Root Causes
1. **`TypeError: Failed to fetch` on all frontend API requests (including `POST /api/v1/auth/login/`):**
   - *Root Cause:* `frontend/src/services/api.ts` attached `X-Device-Id`, `X-Device-Name`, and `Content-Type: application/json` to **every** request (even public `GET`s), triggering CORS `OPTIONS` preflight on every call, while the live Render backend deployment did not yet include `x-device-id` / `x-device-name` in `Access-Control-Allow-Headers`.
2. **Live Backend `503 Service Unavailable` (Supabase):**
   - *Root Cause:* Render's `DATABASE_URL` points to `postgres.tdjgckzsgkzeieklhwod` on `aws-0-ap-south-1.pooler.supabase.com:5432`, which returns `FATAL: (ENOTFOUND) tenant/user ... not found` (paused/deleted Supabase project or outdated pooler connection string).
3. **Public Health Endpoint Information Disclosure:**
   - *Root Cause:* `backend/core/views.py` `health_check` returned raw `str(e)` in JSON, exposing internal database hostnames, IPs, ports, and usernames.
4. **Silent Empty States on Network Errors:**
   - *Root Cause:* `HomePage.tsx`, `ExplorePage.tsx`, and `CafeDetailPage.tsx` caught fetch errors with `console.error` only, rendering empty lists or `"Cafe not found"` instead of an actionable error/retry state.
5. **Duplicate Email Registration & Profile Email Overwrite:**
   - *Root Cause:* `RegisterSerializer` lacked case-insensitive `validate_email` / `validate_username` checks, and `UserSerializer` did not mark `email` and `username` as `read_only_fields`.
6. **Non-numeric Review Rating Filter Crash (`ValueError`):**
   - *Root Cause:* `CafeReviewListCreateView.get_queryset()` passed `?rating=` directly to `qs.filter(rating=rating)`.
7. **Form Label Accessibility (`/login`):**
   - *Root Cause:* `<label>` elements in `AuthPages.tsx` lacked `htmlFor` matching input `id` attributes.

---

## 8. Files Modified & Created
- `backend/core/views.py` — Sanitized `health_check` error output in production (`DEBUG=False`) and logged exception server-side.
- `backend/core/serializers.py` — Added `validate_email` and `validate_username` to `RegisterSerializer`; added `'username'` and `'email'` to `UserSerializer.read_only_fields`.
- `backend/reviews/views.py` — Validated `?rating=` integer range (`1..5`) in `CafeReviewListCreateView`.
- `backend/cafes/views.py` — Enabled `CafeDetailView` to resolve both `slug` and numeric `id`.
- `backend/tests/test_production_readiness.py` — Added 5 automated regression tests covering all backend fixes.
- `frontend/src/services/api.ts` — Scoped `X-Device-Id` / `X-Device-Name` to device-tracked endpoints (`/auth/login/`, `/auth/devices/`), sent `Content-Type` only when a body exists, and added a 25s `AbortController` timeout.
- `frontend/src/pages/HomePage.tsx` — Parallelized `getCafes` + `getCategories` with `Promise.all`, added loading skeleton, error/retry banner, and `document.title`.
- `frontend/src/pages/ExplorePage.tsx` — Added error/retry state and `min-h-[44px]` touch targets.
- `frontend/src/pages/CafeDetailPage.tsx` — Separated 404 vs network/server error states, added dynamic `document.title`, meta description, and `CafeOrCoffeeShop` JSON-LD schema.
- `frontend/src/pages/AuthPages.tsx` — Added `htmlFor`/`id` label associations and `min-h-[44px]` touch targets on `LoginPage`.
- `frontend/src/components/common/Navbar.tsx` — Raised header icon buttons to `44×44px` and added `pb-8` to mobile drawer.
- `frontend/src/components/common/Footer.tsx` — Added `py-1` tap padding to footer links.
- `frontend/index.html`, `frontend/public/robots.txt`, `frontend/public/sitemap.xml` — Added Open Graph, Twitter Card, canonical URL, `theme-color`, and aligned sitemap/robots URLs with `https://cafekhoj.vercel.app/`.

---

## 9. Database Changes
- **None.** No schema migrations or production data modifications were made.

---

## 10. Security Findings
- **FIXED:** Public `/health/` and `/api/v1/health/` no longer leak internal PostgreSQL hostnames/usernames in production.
- **FIXED:** `PATCH /api/v1/auth/me/` can no longer overwrite `email` or `username` without verification.
- **PASS:** `DEBUG` defaults to `False`, `SECRET_KEY` refuses known dev key in production, `CORS_ALLOW_ALL_ORIGINS = DEBUG`, admin endpoints enforce `IsAdminUser`, and no private keys/secrets are exposed in frontend bundles.

---

## 11. Performance Improvements
- **FIXED:** Public `GET` requests no longer trigger CORS `OPTIONS` preflight round-trips (removed unnecessary `X-Device-Id`, `X-Device-Name`, and bodyless `Content-Type` headers on `GET`s).
- **FIXED:** `HomePage` now fetches cafes and categories concurrently via `Promise.all`.
- **PASS:** `CoffeeHero3D` (832.61 kB / 224.46 kB gzip) is already lazy-loaded and disabled on mobile (`< 768px`) and `prefers-reduced-motion: reduce`.

---

## 12. SEO Improvements
- **FIXED:** Added Open Graph, Twitter Card, `theme-color`, and canonical tags to `frontend/index.html`.
- **FIXED:** Added per-cafe dynamic `<title>`, `<meta name="description">`, and `CafeOrCoffeeShop` JSON-LD structured data in `CafeDetailPage.tsx` (using only real database fields).
- **FIXED:** Updated `robots.txt` and `sitemap.xml` to reference `https://cafekhoj.vercel.app/`.

---

## 13. Frontend Build Results
Command: `npm run build` (`tsc && vite build`) in `frontend/`  
Status: **PASS** (0 TypeScript errors, built in `13.93s`):
- `dist/index.html`: `2.52 kB` (gzip `0.96 kB`)
- `dist/assets/index-J2YCw3aX.css`: `43.04 kB` (gzip `7.83 kB`)
- `dist/assets/map-vendor-DPdgNX6r.js`: `154.41 kB` (gzip `45.15 kB`)
- `dist/assets/react-vendor-BPMFOZ0g.js`: `162.83 kB` (gzip `53.15 kB`)
- `dist/assets/index-CYUrkAUS.js`: `267.01 kB` (gzip `55.91 kB`)
- `dist/assets/CoffeeHero3D-CFzoI3PD.js`: `832.61 kB` (gzip `224.46 kB`)

---

## 14. Backend Test Results
Command: `.\.venv\Scripts\python.exe manage.py test` in `backend/`  
Status: **PASS** — `Ran 41 tests in 33.008s — OK` (`System check identified no issues (0 silenced)`), including 5 new regression tests in `backend/tests/test_production_readiness.py`.

---

## 15. Browser Automation Results
- Live `https://cafekhoj.vercel.app/` audited on desktop (`862×698`) and mobile (`375×812`, `320×568`).
- Verified layout, navigation, city switcher, mobile drawer, zero horizontal overflow, and identified the live `x-device-id` CORS preflight + Render Supabase `503` blockers.

---

## 16. Deployment Status
- Local codebase fixes are **complete and verified** via build + test suite.
- Live **Render** (`cafekhoj-api.onrender.com`) and **Vercel** (`cafekhoj.vercel.app`) deployments are **NOT YET UPDATED** with these local changes (git push & platform redeploy required).

---

## 17. Remaining Blockers
1. **BLOCKED — Supabase / Render `DATABASE_URL`:** Render's `DATABASE_URL` currently fails with `FATAL: (ENOTFOUND) tenant/user postgres.tdjgckzsgkzeieklhwod not found` on `aws-0-ap-south-1.pooler.supabase.com:5432`.
   - *Action Required:* In Supabase Dashboard, verify the project is active (not paused/deleted) and copy the current **Session Pooler** (port `5432`) or **Transaction Pooler** (port `6543`) PostgreSQL connection string, then update `DATABASE_URL` in **Render Dashboard → Environment**.
2. **BLOCKED — Redeploy Backend & Frontend:** Commit and push the updated `backend/` and `frontend/` changes to GitHub so Render and Vercel deploy the CORS, security, SEO, and mobile UX fixes, then run `python manage.py migrate` (and `seed_cafekhoj` if the database is fresh).

---

## 18. Final Launch Recommendation
**HOLD LAUNCH** until the two infrastructure blockers above are resolved:
1. Restore/update `DATABASE_URL` on Render so `GET https://cafekhoj-api.onrender.com/api/v1/health/` returns `200 OK` (`{"status": "healthy", "database": "connected"}`).
2. Push the updated code and redeploy both Render and Vercel, then re-verify login (`POST /api/v1/auth/login/`), cafe discovery, and cafe detail pages on `https://cafekhoj.vercel.app/`.
