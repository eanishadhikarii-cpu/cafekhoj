# CafeKhoj Master Business Directory — Production Readiness Audit

## 1. Executive Summary & Verdict
- **Audit Scope:** Database models & migration (`cafes/models.py`, `cafes/migrations/0008_*`), listing status transitions, ownership claims & concurrency, admin authorization, duplicate detection, CSV import/export, business merge integrity, status history, public discovery (`/cafes/`, `/cafes/nearby/`, `/search/`, `/cafes/<slug>/`), subscription independence, and mobile/frontend integration.
- **Final Assessment:** **READY FOR STAGING / PRODUCTION** after applying migration `cafes.0008` on PostgreSQL and running the existing PostgreSQL-specific concurrency tests in CI/staging.

---

## 2. Findings Identified & Fixed

### FINDING-01 (High — Correctness): Archived Businesses Not Excluded from `/nearby/`, `/search/`, and Related Cafes
- **Root Cause:** `CafeListView` excluded `operational_status='ARCHIVED'`, but `CafeNearbyView`, `GlobalSearchView`, and `CafeDetailView` (`related_cafes`) only filtered `publication_status='published'`.
- **Fix:** Added `.exclude(operational_status='ARCHIVED')` to `CafeNearbyView`, `GlobalSearchView`, and `CafeDetailView` (`related_cafes`) in `backend/cafes/views.py`.
- **Verified By:** `test_archived_excluded_from_nearby_and_global_search` (Passed).

### FINDING-02 (High — Data Integrity): Business Merge Omitted Subscriptions, Payments, Photos, Favourites & Rating Recalculation
- **Root Cause:** `AdminDirectoryMergeView` moved `BusinessClaim`, `BusinessMembership`, and `Review`, but did not migrate `Subscription`, `SubscriptionPayment`, `SubscriptionHistory`, `SubscriptionRequest`, `CafePhoto`, `Promotion`, `Notification`, or `Favourite`, did not recalculate `target_cafe` rating aggregates, and did not guard against non-numeric `target_id` or already-archived/merged sources.
- **Fix:** Updated `AdminDirectoryMergeView` in `backend/business/directory_views.py` to validate `target_id` (`400` on invalid/already-archived/merged), migrate all related records cleanly inside `transaction.atomic()`, cancel duplicate active subscriptions when target already has an active subscription, and recalculate `review_count` and `average_rating`.
- **Verified By:** `test_merge_preserves_reviews_subscriptions_payments_photos_and_recalculates_rating` (Passed).

### FINDING-03 (Medium — Concurrency): Race Condition Window in Claim Submission & Claim Review
- **Root Cause:** `BusinessClaimCreateListView.perform_create` and `AdminClaimReviewView.post` checked pending claims/memberships and `listing_status` without row-level locking.
- **Fix:** Wrapped both paths in `transaction.atomic()` with `select_for_update()` on `Cafe` and `BusinessClaim` (`backend/business/views.py`).
- **Verified By:** `test_duplicate_pending_claim_rejected_and_permanently_closed_transition` & `test_claim_approval_sets_claimed_separate_from_verified` (Passed).

### FINDING-04 (Medium — State Consistency): Bulk `VERIFIED -> CLAIMED` Transition Reverted by `Cafe.save()`
- **Root Cause:** `AdminDirectoryBulkStatusView` did not reset `verification_status = 'unverified'` when setting `listing_status = 'CLAIMED'`, causing `Cafe.save()`'s sync logic to flip `listing_status` back to `'VERIFIED'`.
- **Fix:** Reset `verification_status = 'unverified'` for both `'UNVERIFIED'` and `'CLAIMED'` in `AdminDirectoryBulkStatusView` (`backend/business/directory_views.py`).
- **Verified By:** `test_bulk_status_verified_to_claimed_syncs_verification_status` (Passed).

### FINDING-05 (Medium — Security / CWE-1236): CSV Formula Injection in Directory Export
- **Root Cause:** `AdminDirectoryCSVExportView` wrote unescaped text fields directly into CSV cells.
- **Fix:** Added `_csv_safe()` helper to prefix leading `=`, `+`, `-`, `@`, `\t`, `\r` characters with `'` on all exported text columns (`backend/business/directory_views.py`).
- **Verified By:** `test_csv_export_neutralizes_formula_injection_and_blocks_non_admin` (Passed).

### FINDING-06 (Low — Query Correctness): M2M Category Filter Duplicates in Admin List
- **Root Cause:** `AdminDirectoryBusinessListCreateView` filtered `categories__slug=category` without `.distinct()`.
- **Fix:** Added `.distinct()` to the category filter branch in `backend/business/directory_views.py`.

---

## 3. Audit Checklist & Tests Performed

| Area | Status | Evidence |
|---|---|---|
| Model & Migration Consistency | Pass | `python manage.py check` (0 issues), `makemigrations --check --dry-run` (No changes detected) |
| Listing Status Transitions (`UNVERIFIED`/`CLAIMED`/`VERIFIED`) | Pass | `test_claim_approval_sets_claimed_separate_from_verified`, `test_claim_rejection_reverts_claimed_to_unverified`, `test_bulk_status_verified_to_claimed_syncs_verification_status` |
| Ownership Claim Security & Duplicate Prevention | Pass | `test_duplicate_pending_claim_rejected_and_permanently_closed_transition`, `select_for_update()` locking |
| Admin Authorization & Mass-Assignment Protection | Pass | `test_security_non_admin_cannot_verify_or_change_listing_status` |
| Duplicate Detection & Merge Integrity | Pass | `test_directory_create_defaults_unverified_and_detects_duplicates`, `test_merge_preserves_reviews_subscriptions_payments_photos_and_recalculates_rating` |
| CSV Import/Export Security | Pass | `test_csv_import_forces_unverified_and_export_and_template_work`, `test_csv_export_neutralizes_formula_injection_and_blocks_non_admin` |
| Public Discovery & Archived/Closed Handling | Pass | `test_public_discovery_includes_unverified_and_excludes_archived`, `test_archived_excluded_from_nearby_and_global_search` |
| Subscription Independence | Pass | `test_directory_and_subscription_independence` |
| Master Directory Test Suite | **13 / 13 Passed** | `pytest tests/test_master_directory.py` |

## 4. Remaining Risks & Pre-Deploy Requirements
1. **Migration Execution Required:** `cafes/migrations/0008_businessstatushistory_cafe_business_type_and_more.py` must be applied to Supabase PostgreSQL during deployment (`python manage.py migrate cafes 0008`).
2. **PostgreSQL Concurrency Verification:** `test_concurrent_cafe_id_sequence_is_unique` and `select_for_update()` row-locking should be executed against PostgreSQL in CI/staging (SQLite skips multi-thread `select_for_update`).
3. **Production Data Guard:** No production records were modified during this audit.
