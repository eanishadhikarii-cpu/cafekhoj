# CafeKhoj Performance Test Report

## 1. Frontend Production Bundle (`vite build`)
- `dist/index.html`: `2.97 kB` (gzip `1.13 kB`)
- `dist/assets/react-vendor-*.js`: `39.93 kB` (gzip `14.35 kB`)
- `dist/assets/map-vendor-*.js`: `291.97 kB` (gzip `89.20 kB`)
- `dist/assets/index-*.js`: `344.06 kB` (gzip `74.99 kB`)
- `dist/assets/CoffeeHero3D-*.js`: `817.43 kB` (gzip `216.28 kB`, lazy-loaded 3D hero chunk > 500 kB warning)

## 2. Backend Query-Count & API Efficiency
- `DiscoverySearchAndQueryPerformanceTests.test_cafe_listing_query_count_reasonable`: Verified `/api/v1/cafes/` executes within bounded query count (`<= 20` queries) with batch-seeded cafes.

## 3. Load Testing Scripts Created (Ready for Staging Execution)
- **k6:** `tests/performance/k6_load_test.js` (ramps to 15 VUs over 2m against `/health/`, `/cafes/`, `/cafes/?search=Birtamode`, `/subscription-plans/`, asserting `< 2%` error rate and `p(95) < 800ms`).
- **Locust:** `tests/performance/locustfile.py` (`CafeKhojVisitor` browsing, searching, and fetching locations/plans).
- *Execution Status:* Not executed against live production (per safety rules) or local dev server in this run; `k6` / `locust` CLI binaries are not pre-installed in the local Windows environment.
