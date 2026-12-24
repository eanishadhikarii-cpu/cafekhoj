# Subscription Launch Checklist

## Current status

- [x] Subscription models, request/payment/history/notification records, and admin/owner UI have been added in the current working tree.
- [x] Cafe ID sequence and existing-cafe backfill migrations are present.
- [x] Central entitlement service and scheduled lifecycle command are present.
- [x] Frontend TypeScript check passes.
- [ ] Backend dependency environment restored and Django checks pass.
- [ ] Backend automated suite expanded to cover the complete requested matrix and passes.
- [ ] Frontend production build passes outside the current sandbox restriction.
- [ ] PostgreSQL migration and concurrency checks pass.
- [ ] Render hourly Cron Job is provisioned and verified in staging.
- [ ] Email delivery and five-attempt notification retry behavior verified.
- [ ] End-to-end request → verification → activation → warning → expiry → privilege revocation passes.
- [ ] Existing authentication, cafe registration/listing, Cloudinary uploads/deletion, reviews, and mobile layouts are regression-checked.
- [ ] Production migration, rollback, CORS, and environment variables reviewed before release.

## Release gate

Do not mark the feature ready for production while any unchecked item above remains. Current blockers are documented in `SUBSCRIPTION_TEST_REPORT.md`; especially, backend tests and PostgreSQL end-to-end authorization/expiry checks have not passed in this workspace.
