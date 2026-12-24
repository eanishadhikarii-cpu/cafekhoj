# CafeKhoj — Third-Round Security Assessment

## Scope & Methodology

This third-round assessment independently audited all 15 requested security domains across the CafeKhoj Django/DRF backend, React/TypeScript/Vite frontend, Cloudinary integration, Google Places sync, and CI/CD workflows, excluding already-fixed Round 1 & Round 2 findings (`VULN-01` through `VULN-15`) except for regression verification.

---

## Findings Register (Round 3)

### R3-VULN-01: Excessive Data Exposure (PII Leakage) in Public Reviews API
- **Severity:** High
- **Affected Files & Endpoints:** `backend/reviews/serializers.py` (`ReviewSerializer`), `backend/core/serializers.py` (`UserSerializer`), `GET /api/v1/cafes/<cafe_id>/reviews/`
- **Root Cause:** `ReviewSerializer` serialized `user` with `UserSerializer`, which includes `email`, `phone`, `role`, `operator_relationship`, `avatar_public_id`, and `is_email_verified`.
- **Safe Proof of Concept:** An unauthenticated `GET /api/v1/cafes/1/reviews/` returned `user.email` and `user.phone` for every reviewer.
- **Potential Impact:** Mass harvesting of customer and operator email addresses, phone numbers, and account roles without authentication.
- **Recommended Fix:** Introduce `PublicUserSerializer` (`id`, `username`, `first_name`, `last_name`, `avatar_url`) and use it in `ReviewSerializer`.

### R3-VULN-02: URL Scheme Validation Bypass in Profile Avatar & Change Requests
- **Severity:** Medium
- **Affected Files & Endpoints:** `backend/core/serializers.py` (`UserSerializer`), `backend/cafes/views.py` (`CafeChangeRequestReviewView`), `PATCH /api/v1/auth/me/`, `POST /api/v1/cafe-change-requests/<id>/review/`
- **Root Cause:** `UserSerializer.avatar_url` accepted non-HTTPS URLs (`http://127.0.0.1/...`), and `CafeChangeRequestReviewView` wrote `proposed_changes` (`website`, `cover_image_url`, social links) directly to `Cafe` without validating URL schemes.
- **Safe Proof of Concept:** Submitting `{"avatar_url": "http://127.0.0.1/internal.png"}` to `/api/v1/auth/me/` or approving a `CafeChangeRequest` containing `{"website": "javascript:alert(1)"}` bypassed `CafeWriteSerializer` URL checks.
- **Potential Impact:** Stored unsafe link schemes (`javascript:`) or plaintext/internal URLs in user/cafe profiles.
- **Recommended Fix:** Enforce `https://` on `avatar_url` and `cover_image_url`, and `http(s)://` on `website`/`social_*` inside both `UserSerializer` and `CafeChangeRequestReviewView`.

### R3-VULN-03: Google Places API Key / Exception Leakage Risk
- **Severity:** Medium
- **Affected Files & Endpoints:** `backend/cafes/google_places.py` (`sync_cafe_google_places`), `POST /api/v1/admin-api/cafes/<id>/sync-google/`
- **Root Cause:** `sync_cafe_google_places` interpolated raw `{exc}` into both logs and the JSON `message` returned by `AdminCafeSyncGoogleView`, while `find_url` / `details_url` include `?key={api_key}`.
- **Safe Proof of Concept:** Mocking `urllib.request.urlopen` to raise an exception containing `key=SECRET_GOOGLE_KEY_XYZ` caused the secret string to appear in the returned `message`.
- **Potential Impact:** Disclosure of `GOOGLE_PLACES_API_KEY` or internal HTTP client stack details in logs/admin responses.
- **Recommended Fix:** Log only `exc.__class__.__name__` and return a generic error message.

### R3-VULN-04: Non-Atomic Privilege Promotion & Race Condition in Admin Delegation
- **Severity:** Medium
- **Affected Files & Endpoints:** `backend/core/views.py` (`AdminPlatformDelegateView`), `POST /api/v1/admin-api/administrators/delegate/`
- **Root Cause:** The 2-administrator cap check (`PlatformAdministrator.objects.count() >= 2`) and `user.is_superuser = True` promotion were executed outside `transaction.atomic()` without row locking.
- **Safe Proof of Concept:** Concurrent delegation requests or a `PlatformAdministrator.objects.create()` failure after `user.save()` could leave a promoted superuser without a `PlatformAdministrator` record or race the 2-admin limit.
- **Potential Impact:** Inconsistent superuser state or bypass of the 2-administrator policy under concurrency.
- **Recommended Fix:** Wrap the count check (`select_for_update()`), user promotion, and `PlatformAdministrator.objects.create()` in `transaction.atomic()`.

### R3-VULN-05: Unbounded Radius/NaN & Oversized CSV Import Exhaustion
- **Severity:** Medium
- **Affected Files & Endpoints:** `backend/cafes/views.py` (`CafeNearbyView`), `backend/business/views.py` (`AdminCSVImportView`), `GET /api/v1/cafes/nearby/`, `POST /api/v1/admin-api/import/`
- **Root Cause:** `CafeNearbyView` accepted `NaN`/`Infinity` and unbounded `radius` values; `AdminCSVImportView` accepted unbounded CSV file/text sizes into memory.
- **Safe Proof of Concept:** Sending `?lat=nan&lng=87.99` or `?radius=50000` to `/api/v1/cafes/nearby/`, or posting a multi-megabyte CSV payload to `/api/v1/admin-api/import/`.
- **Potential Impact:** Memory/CPU resource exhaustion and malformed distance sorting.
- **Recommended Fix:** Enforce `math.isfinite()` and `0 < radius <= 100` in `CafeNearbyView`, and enforce a 2 MB size cap in `AdminCSVImportView`.

### R3-VULN-06: Unvalidated Report Resolution Status
- **Severity:** Low
- **Affected Files & Endpoints:** `backend/business/views.py` (`AdminReportResolveView`), `POST /api/v1/admin-api/reports/<id>/resolve/`
- **Root Cause:** `AdminReportResolveView` saved `request.data.get('status')` without validating against `ReviewReport.STATUS_CHOICES`.
- **Safe Proof of Concept:** Sending `{"status": "arbitrary_unvalidated_status"}` returned HTTP 200 and persisted an invalid status.
- **Potential Impact:** Corrupted moderation state and inconsistent admin dashboard filtering.
- **Recommended Fix:** Validate `status` against `dict(ReviewReport.STATUS_CHOICES)` and return HTTP 400 on invalid values.

---

## Domains Assessed With No New Vulnerabilities Found (Beyond Rounds 1–2)
- **SQL Injection:** Verified ORM parameterization across all views; zero `.raw()`, `.extra()`, or `cursor.execute()` calls found.
- **DOM/Stored XSS:** Verified zero `dangerouslySetInnerHTML`, `eval()`, or `innerHTML` usage in `frontend/src/`; all `target="_blank"` links now include `rel="noopener noreferrer"`.
- **JWT & Refresh Security:** Verified `PasswordVersionJWTAuthentication`, `CookieJWTAuthentication`, `ROTATE_REFRESH_TOKENS=True`, `BLACKLIST_AFTER_ROTATION=True`, `LogoutView`, and `Cache-Control: no-store`.
- **Dependency Audits:** Still **NOT EXECUTED / BLOCKED** locally (offline sandbox + missing `pip-audit`).
