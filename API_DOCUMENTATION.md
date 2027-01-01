# CafeKhoj Master Business Directory API Documentation

## Public Discovery Endpoints (`AllowAny`)
- `GET /api/v1/cafes/` — Lists all published, non-archived businesses (`UNVERIFIED`, `CLAIMED`, `VERIFIED`).
  - Filters: `city`, `category`, `facility`, `price`, `min_rating`, `verified`, `listing_status` (`UNVERIFIED` | `CLAIMED` | `VERIFIED`), `business_type`, `has_coordinates`, `open_now`, `search`, `sort`.
- `GET /api/v1/cafes/<slug>/` — Full business profile including `directory_uuid`, `cafe_code`, `listing_status`, `operational_status`, `business_type`, `municipality`, `ward_number`, `data_source`.

## Business Owner Claim & Profile Endpoints (`IsAuthenticated`)
- `GET / POST /api/v1/business-claims/` — List own claims or submit a new claim (Turnstile-protected).
- `PATCH /api/v1/cafes/<id>/update/` — Update permitted owner fields (`listing_status`, `verification_status`, `operational_status`, `publication_status` are stripped for non-admins).

## Admin Master Directory Endpoints (`IsAdminUser`)
- `GET /api/v1/admin-api/directory/overview/` — 9 directory statistics (total, verified, claimed, unverified, active, temp closed, perm closed, Birtamode, Damak).
- `GET / POST /api/v1/admin-api/directory/businesses/` — Paginated search/filter + create (409 on duplicate unless `force_create=true`).
- `GET / PATCH / DELETE /api/v1/admin-api/directory/businesses/<id>/` — View, edit, or archive (`DELETE`) a record.
- `POST /api/v1/admin-api/directory/businesses/<id>/status/` — Controlled `listing_status` and `operational_status` transitions with `BusinessStatusHistory`.
- `GET /api/v1/admin-api/directory/businesses/<id>/history/` — Status transition audit trail.
- `POST /api/v1/admin-api/directory/businesses/<id>/merge/` — Merge duplicate into `target_id` and archive source.
- `POST /api/v1/admin-api/directory/bulk-status/` — Bulk status update for `cafe_ids`.
- `GET /api/v1/admin-api/directory/export-csv/` — CSV export.
- `GET /api/v1/admin-api/directory/csv-template/` — CSV import template.
- `POST /api/v1/admin-api/import/` — Bulk CSV import with `dry_run` preview.
