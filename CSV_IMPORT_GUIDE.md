# CafeKhoj Master Directory CSV Import & Export Guide

## 1. CSV Template
Download from `GET /api/v1/admin-api/directory/csv-template/` (or the **CSV Template** button in Admin Dashboard → **Master Directory**).

### Supported Columns
- **Required:** `name`, `address`, `city`, `latitude`, `longitude`
- **Optional:** `district`, `municipality`, `ward_number` (1–35), `business_type`, `subcategory`, `price_range` (`budget`, `moderate`, `premium`), `phone`, `email`, `website`, `social_facebook`, `social_instagram`, `data_source` (`google_maps`, `official_website`, `facebook`, `instagram`, `public_directory`, `manual_submission`, `other`), `tagline`, `description`

## 2. Import Safety Rules
- Supports `dry_run=true` preview before committing records.
- Maximum file/payload size: `2 MB`.
- Coordinates validated strictly (`-90 <= lat <= 90`, `-180 <= lng <= 180`).
- Multi-signal duplicate detection (`Cafe.find_potential_duplicates`) checks normalized phone, `name + city + address`, and `name + geo proximity (~50m)`.
- **All imported rows strictly default to `listing_status = 'UNVERIFIED'`** and are never auto-verified.

## 3. Export
- `GET /api/v1/admin-api/directory/export-csv/` (supports `?city=` and `?listing_status=` filters).
