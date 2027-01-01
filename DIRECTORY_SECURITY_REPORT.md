# CafeKhoj Master Business Directory Security Report

## 1. Access Control & Authorization
- All `/api/v1/admin-api/directory/*` endpoints enforce `permissions.IsAdminUser`.
- `CafeWriteSerializer.validate()` strips `listing_status`, `verification_status`, `publication_status`, `operational_status`, `data_source`, and `is_sample_data` for non-admin users, preventing mass-assignment privilege escalation.
- Ownership claims (`POST /api/v1/business-claims/`) require authentication, Cloudflare Turnstile verification (`claim_cafe`), rate limiting (`public_inquiry`), and prevent duplicate pending claims or self-approval.
- Claim approval sets `listing_status = 'CLAIMED'`, never `'VERIFIED'`, keeping ownership separate from administrator business verification.

## 2. Input, CSV & File Security
- `AdminCSVImportView` enforces a `2 MB` size cap, numeric coordinate bounds, multi-signal duplicate detection, and forces `listing_status = 'UNVERIFIED'` on all imported rows.
- `CafeWriteSerializer` validates `http(s)` URLs for `website`, `social_instagram`, `social_facebook` and `https` for `cover_image_url`.

## 3. Auditability
- Every directory creation, edit, archive, merge, status transition, claim submission, and claim review writes to `BusinessStatusHistory` and/or `AuditLog`.
