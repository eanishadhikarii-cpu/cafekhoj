# Subscription API

All routes are under `/api/v1/`. Authenticated endpoints use the existing CafeKhoj JWT authentication.

## Public and owner routes

| Method | Route | Access | Purpose |
| --- | --- | --- | --- |
| GET | `/subscription-plans/` | Public | Active plans and configured privileges |
| GET | `/cafes/{cafe_id}/entitlements/` | Public | Public entitlement summary; no owner or payment data |
| GET | `/subscriptions/status/?cafe_id={id}` | Cafe owner/admin | Own cafe subscription, requests, payment and history |
| POST | `/subscriptions/request/` | Cafe owner/admin | Request a paid plan, upgrade, or renewal; never activates it |
| POST | `/subscriptions/cancel-request/` | Cafe owner/admin | Schedule cancellation at period end |
| GET | `/notifications/?scope=owner` | Authenticated owner | Own notification feed and unread count |
| POST | `/notifications/{id}/read/` | Recipient/admin | Mark a notification read |
| POST | `/notifications/read-all/` | Recipient/admin | Mark own notifications read |
| GET | `/business/analytics/advanced/?cafe_id={id}` | Owner with entitlement/admin | Advanced analytics |

Paid request fields: `cafe_id`, `plan_id`, `request_type` (`new`, `upgrade`, `downgrade`, `renewal`), optional `payment_method`, `payment_reference`, and `reason`. Price and duration are taken from the configured plan; approval remains an administrator action.

## Administrator routes

All `/admin-api/subscriptions/` routes require an authenticated staff administrator.

| Method | Route | Purpose |
| --- | --- | --- |
| GET | `overview/` | Metrics and cafe records; supports `q`, `plan`, `status` |
| GET/POST | `plans/` | List or create plans |
| GET/PATCH/DELETE | `plans/{id}/` | Retrieve, edit, or delete a plan |
| POST | `assign/` | Assign and activate a plan by `cafe_id` or `cafe_code` |
| POST | `{subscription_id}/action/` | Admin lifecycle/privilege action |
| GET | `requests/` | Filter requests by `status`, `request_type`, `q` |
| POST | `requests/{id}/review/` | Approve/reject, verify payment, optionally assign another plan |
| GET | `history/` | Searchable subscription history |
| POST | `{subscription_id}/verify/` | Compatibility route for older pending-payment records |

The assign body accepts `plan_id`, `started_at` (ISO timestamp), `duration_days`, `privilege_overrides`, `payment_reference`, `payment_method`, and `notes`. Action names are `upgrade`, `downgrade`, `customize_privileges`, `extend`, `renew`, `suspend`, `reactivate`, `cancel`, and `revoke_privileges`.

## Security notes

Owner routes validate `BusinessMembership` against the requested cafe. Admin mutations use server-side admin permissions. Request status, payment verification, subscription dates, and privilege overrides are not owner-writable. Paid API operations must continue to call the central entitlement service; frontend visibility alone is not authorization.
