# CafeKhoj Subscription System

## Design

Subscriptions are managed in the existing Django `business` app. `SubscriptionPlan` stores current catalog configuration; `PlanFeature` and `default_privileges` configure entitlements. `Subscription` stores each assigned period, payment reference, admin overrides, a privilege snapshot, and a terms snapshot so later catalog edits do not rewrite what the cafe received. `SubscriptionRequest`, `SubscriptionPayment`, `SubscriptionHistory`, and `Notification` record owner requests, verification, lifecycle actions, and delivery state.

`Cafe.cafe_code` is a permanent `CK-000001` identifier backed by `CafeIdSequence` and a unique database constraint. The data migration backfills existing cafes in ID order and sets the counter above the highest existing numeric code. Cafe deletion does not decrement the counter.

`business.entitlements.get_cafe_entitlements(cafe_id)` is the server-side entitlement source. It evaluates the active status and exact expiry timestamp, starts from Free Explorer, then applies the assigned plan snapshot and admin overrides. Cafe data remains intact when a subscription expires.

Paid feature writes and reads must check this service in the backend. Current API checks cover menu editing, photo limits, promotion campaigns, review replies, and advanced analytics. Admins use the subscription endpoints to assign/activate, customize, extend, suspend, reactivate, cancel, or revoke a subscription. Owner plan submissions do not activate paid access.

## Lifecycle

Run `python manage.py process_subscriptions` from the backend directory. The command is designed for hourly execution: it expires periods at `ends_at <= now`, records history, creates a Free Explorer record, and creates 7, 3, and 1 Kathmandu-calendar-day warnings with deduplication keys. In-app notifications are always recorded; warning and expiry messages also attempt email delivery using Django's configured mail backend. Failed owner email notifications are tracked and retried on later hourly runs up to five attempts.

## Date semantics

Activation timestamps are timezone-aware. `ends_at` is the exclusive boundary: access is active while `now < ends_at` and ends exactly at `ends_at`. An N-day period is stored as `start + N days`. Remaining-day display and reminder-day calculation use `Asia/Kathmandu`.

## Main code locations

- Models: `backend/business/models.py`, `backend/cafes/models.py`
- Entitlement and lifecycle service: `backend/business/entitlements.py`
- API views and routes: `backend/business/views.py`, `backend/business/urls.py`
- Scheduled command: `backend/business/management/commands/process_subscriptions.py`
- Admin and owner interfaces: `frontend/src/pages/admin/AdminDashboardPage.tsx`, `frontend/src/pages/business/BusinessDashboardPage.tsx`, `frontend/src/pages/business/BusinessBillingPage.tsx`
