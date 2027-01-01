# CafeKhoj Master Directory Database Migration Guide

## Migration Added
- `cafes/migrations/0008_businessstatushistory_cafe_business_type_and_more.py`
  - Adds `directory_uuid` (non-null unique UUID backfilled safely via `RunPython(populate_directory_fields)`), `business_type`, `subcategory`, `municipality`, `ward_number`, `listing_status`, `operational_status`, `data_source`, `verified_by`, `last_confirmed_at`, `merged_into`, and DB indexes on `name`, `(listing_status, operational_status)`, `(business_type, listing_status)`.
  - Syncs existing `verification_status='verified'` rows to `listing_status='VERIFIED'`.
  - Creates `cafes.BusinessStatusHistory`.

## Safe Execution
1. Back up PostgreSQL / Supabase before running migrations.
2. Verify migration state:
   ```bash
   cd backend
   python manage.py migrate --plan
   ```
3. Apply migration:
   ```bash
   python manage.py migrate cafes 0008
   ```

## Rollback Procedure
To roll back `cafes` to `0007` without affecting `core`, `reviews`, or `business` tables:
```bash
cd backend
python manage.py migrate cafes 0007_alter_cafe_latitude_alter_cafe_longitude
```
