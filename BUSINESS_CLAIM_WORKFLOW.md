# CafeKhoj Business Claim Workflow

1. **Discovery:** A visitor or business owner finds their business on `/explore`, `/map`, or `/cafes/:slug`.
2. **Claim Initiation:** On unclaimed profiles, the owner clicks **Claim this listing** (`/business/claim?cafe_id=<id>`), signs in or registers, and submits `business_role`, `contact_phone`, `contact_email`, and `evidence_reference` (e.g., PAN/VAT or municipality permit).
3. **Admin Notification & Review:** `BusinessClaimCreateListView` blocks duplicate pending claims and existing members, creates an `AdminNotification` + `AuditLog`, and queues the claim for review.
4. **Approval (`POST /api/v1/admin-api/claims/<id>/review/` with `{"decision": "approve"}`):**
   - Creates `BusinessMembership(role='owner')`.
   - Transitions `UNVERIFIED -> CLAIMED` (keeping `VERIFIED` separate for explicit business verification).
   - Records `BusinessStatusHistory`, `AuditLog`, and an owner `Notification`.
5. **Rejection (`{"decision": "reject"}`):**
   - Marks claim `rejected`, notifies claimant, and if no other approved claims exist and the listing was `CLAIMED`, reverts `CLAIMED -> UNVERIFIED`.
