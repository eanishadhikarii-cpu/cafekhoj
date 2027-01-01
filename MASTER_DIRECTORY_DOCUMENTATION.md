# CafeKhoj Master Business Directory Documentation

## 1. Overview
The **CafeKhoj Master Business Directory** centralizes all discoverable food and beverage businesses across **Birtamode** and **Damak** (Jhapa, Koshi Province, Nepal) — including cafes, coffee shops, restaurants, fast-food outlets, bakeries, dessert shops, ice cream parlours, juice bars, bubble tea shops, tea shops / chiya pasals, lounges, khaja ghars, local eateries, and food courts.

Every business is discoverable in public search regardless of whether the owner has registered or purchased a subscription.

## 2. Listing & Operational Statuses
### Listing Status (`Cafe.listing_status`)
- **`UNVERIFIED`** (Default): Business discovered via admin entry or CSV import; details not yet confirmed. Appears in public discovery with a subtle **Unverified** notice and no Verified badge.
- **`CLAIMED`**: Ownership claim submitted and approved by an administrator (`BusinessMembership` created). Displays a **Claimed** badge.
- **`VERIFIED`**: Business information reviewed and confirmed by an administrator (`verified_by`, `last_verified_at`, `last_confirmed_at`). Displays an official **Verified** badge.

### Controlled Transitions
- `UNVERIFIED -> CLAIMED -> VERIFIED`
- `UNVERIFIED -> VERIFIED`
- `CLAIMED -> UNVERIFIED` (when a claim is rejected or revoked)
- Every transition is logged in `BusinessStatusHistory` and `AuditLog`.

### Operational Status (`Cafe.operational_status`)
- `ACTIVE`, `TEMPORARILY_CLOSED`, `PERMANENTLY_CLOSED`, `ARCHIVED`

## 3. Independence from Subscriptions
- Directory visibility (`UNVERIFIED` / `CLAIMED` / `VERIFIED`) does **not** require registration or a paid subscription.
- Verifying a business does **not** grant paid subscription entitlements.
- Purchasing a paid subscription does **not** automatically mark a listing as `VERIFIED`.
