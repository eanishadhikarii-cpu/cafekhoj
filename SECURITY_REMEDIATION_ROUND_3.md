# CafeKhoj — Third-Round Security Remediation Summary

## Remediations Implemented

| ID | Fix Summary | Modified Files | Verification Test | Status |
|----|-------------|----------------|-------------------|--------|
| R3-VULN-01 | Created `PublicUserSerializer` (`id`, `username`, `first_name`, `last_name`, `avatar_url`) and switched `ReviewSerializer.user` to use it so PII (`email`, `phone`, `role`) is never exposed on public review endpoints. | `backend/core/serializers.py`, `backend/reviews/serializers.py` | `test_public_reviews_do_not_expose_reviewer_email_or_phone` | Fixed & Verified |
| R3-VULN-02 | Added `validate_avatar_url` (`https://` required) on `UserSerializer` and URL scheme validation (`https://` for `cover_image_url`, `http(s)://` for `website`/social links) in `CafeChangeRequestReviewView`. | `backend/core/serializers.py`, `backend/cafes/views.py` | `test_profile_avatar_and_change_request_reject_unsafe_url_schemes` | Fixed & Verified |
| R3-VULN-03 | Removed raw exception string interpolation from `sync_cafe_google_places` logs and returned JSON error message. | `backend/cafes/google_places.py` | `test_google_places_error_does_not_leak_api_key_in_message` | Fixed & Verified |
| R3-VULN-04 | Wrapped `AdminPlatformDelegateView.post` in `transaction.atomic()` with `PlatformAdministrator.objects.select_for_update()` before promoting user accounts. | `backend/core/views.py` | Existing `test_max_two_platform_administrators_limit` | Fixed & Verified |
| R3-VULN-05 | Added `math.isfinite()` and bounds checks (`0 < radius <= 100` km, valid lat/lng) in `CafeNearbyView`, and a 2 MB size cap in `AdminCSVImportView`. | `backend/cafes/views.py`, `backend/business/views.py` | `test_nearby_rejects_nan_and_excessive_radius`, `test_csv_import_rejects_oversized_payload` | Fixed & Verified |
| R3-VULN-06 | Added `ReviewReport.STATUS_CHOICES` validation in `AdminReportResolveView`. | `backend/business/views.py` | `test_admin_report_resolve_validates_status_choices` | Fixed & Verified |

## Open / External Items
- **Dependency Vulnerability Scanning (`pip-audit`, `npm audit`):** Configured in `.github/workflows/security-checks.yml`, not yet executed due to offline sandbox / missing local `pip-audit` package.
- **Infrastructure & Migration Steps:** Redis provisioning (`REDIS_URL`), `token_blacklist` DB migration, and live cross-origin staging cookie/CSRF testing remain pending deployment.
