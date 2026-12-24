# CafeKhoj — Independent Final Security Verification

## 1. Verification Methodology

This document records an independent, source-code-level verification of all 21 reported vulnerabilities across Rounds 1, 2, and 3 (`VULN-01`–`VULN-15` and `R3-VULN-01`–`R3-VULN-06`), without relying solely on prior reports or test names.

---

## 2. Independent Source-Code Verification Matrix

| ID | Reported Vulnerability | Verification Result | Source-Code Evidence |
|----|------------------------|---------------------|----------------------|
| VULN-01 | Login Brute-Force & Rate Limiting | **Verified Fixed (with Infra Caveat)** | `LoginView` (`backend/core/views.py`) applies `CafeKhojScopedRateThrottle` (`5/min`) and progressive `get_login_lockout_remaining` / `record_login_failure` (`backend/core/throttling.py`). Multi-instance enforcement requires `REDIS_URL` (`OPEN-02`). |
| VULN-02 | Cross-Cafe Menu Item IDOR | **Verified Fixed** | `MenuItemDetailView.perform_update` & `MenuItemListCreateView.perform_create` (`backend/cafes/views.py`) verify `BusinessMembership` and reject `cafe` or `menu_category.cafe_id` reassignment for non-admins. |
| VULN-03 | Promotion Data Authorization | **Verified Fixed** | `PromotionListCreateView.get_queryset` & `PromotionDetailView` (`backend/business/views.py`) restrict non-active promotions to `BusinessMembership` or admins and block cross-cafe `cafe` updates. |
| VULN-04 | OTP & Registration Abuse | **Verified Fixed** | `RegisterView`, `VerifyOTPView`, `ResendOTPView`, `PasswordResetRequestView`, `PasswordResetConfirmView` (`backend/core/views.py`) are throttled; `EmailOTP.verify_otp` (`backend/core/models.py`) uses `transaction.atomic()` + `select_for_update()` + keyed HMAC-SHA256; resend/reset avoid email enumeration. |
| VULN-05 | Weak Device Identification | **Verified Fixed** | `getOrCreateDeviceId()` (`frontend/src/services/api.ts`) uses `crypto.randomUUID()`; `get_device_identifier()` sanitizes input; device requests/approvals/revocations write `AuditLog`. |
| VULN-06 | Production HTTPS & Django Security Config | **Verified Fixed** | `backend/cafekhoj/settings.py` enables `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS=31536000`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SESSION_COOKIE_HTTPONLY=True`, `X_FRAME_OPTIONS='DENY'`, and `load_dotenv(..., override=False)` when `DEBUG=False`. |
| VULN-07 | JWT Tokens in `localStorage` | **Verified Fixed (with Open Gap `OPEN-01`, `OPEN-03`)** | `CookieJWTAuthentication` (`backend/core/authentication.py`), `LoginView`, `CookieTokenRefreshView`, `LogoutView` (`backend/core/views.py`), `api.ts`, and `AuthContext.tsx` use `HttpOnly` cookies + `X-CSRFToken` + `token_blacklist`. Note: `is_suspended` is not checked on existing JWTs/refresh (`OPEN-01`). |
| VULN-08 | Public Analytics Endpoint Abuse | **Verified Fixed** | `AnalyticsTrackView` (`60/min` throttle) & `AnalyticsEventSerializer` (`anonymous_session_id` regex/max 120 chars, `metadata` <= 10 keys and <= 2048 bytes). |
| VULN-09 | Wildcard CORS Regex with Credentials | **Verified Fixed** | `CORS_ALLOWED_ORIGIN_REGEXES` removed from `backend/cafekhoj/settings.py`; only explicit `CORS_ALLOWED_ORIGINS` are permitted with `CORS_ALLOW_CREDENTIALS=True`. |
| VULN-10 | Redis Cache Outage Crash Risk | **Verified Fixed** | `_safe_cache_get/set/delete` & `CafeKhojScopedRateThrottle.allow_request()` (`backend/core/throttling.py`) catch cache exceptions and fail safely without HTTP 500. |
| VULN-11 | Cafe Staff Subscription/Cancellation Access | **Verified Fixed** | `SubscriptionInquiryView`, `OwnerSubscriptionRequestCreateView`, `OwnerCancellationRequestView` (`backend/business/views.py`) require `role__in=('owner', 'manager')` or platform admin. |
| VULN-12 | Verified Payment Reference Replay | **Verified Fixed** | `OwnerSubscriptionRequestCreateView` (`backend/business/views.py`) rejects any `payment_reference` already marked `VERIFIED` in `SubscriptionPayment`. |
| VULN-13 | Unthrottled Upload/Review/Search & Helpful-Vote Spam | **Verified Fixed** | Scoped throttles (`upload`, `review_create`, `search`, `helpful`) and 24-hour per-user `helpful` deduplication implemented in `core/views.py`, `cafes/views.py`, and `reviews/views.py`. |
| VULN-14 | Unsafe URL Schemes & Missing `noopener` | **Verified Fixed** | `https://` required on `image_url`/`cover_image_url`, `http(s)://` on `website`/social links, `rel="noopener noreferrer"` on `target="_blank"` links in `AuthPages.tsx` & `CafeDetailPage.tsx`. |
| VULN-15 | Missing `Cache-Control: no-store` on Auth/Profile | **Verified Fixed** | `_set_auth_cookies` and `MeView.get()` (`backend/core/views.py`) set `Cache-Control: no-store`. |
| R3-VULN-01 | Public Reviews PII Exposure | **Verified Fixed** | `ReviewSerializer.user` (`backend/reviews/serializers.py`) uses `PublicUserSerializer` (`id`, `username`, `first_name`, `last_name`, `avatar_url`). |
| R3-VULN-02 | URL Scheme Bypass in Avatar & Change Requests | **Verified Fixed** | `UserSerializer.validate_avatar_url` and `CafeChangeRequestReviewView` enforce URL scheme checks. |
| R3-VULN-03 | Google Places Exception / API Key Leakage | **Verified Fixed** | `sync_cafe_google_places` (`backend/cafes/google_places.py`) logs only `exc.__class__.__name__` and returns a generic error message. |
| R3-VULN-04 | Non-Atomic Admin Delegation Race Condition | **Verified Fixed** | `AdminPlatformDelegateView.post` (`backend/core/views.py`) uses `transaction.atomic()` and `PlatformAdministrator.objects.select_for_update()`. |
| R3-VULN-05 | Unbounded `nearby` Radius/NaN & CSV Size | **Verified Fixed** | `CafeNearbyView` validates `math.isfinite()` and `0 < radius <= 100`; `AdminCSVImportView` enforces a 2 MB limit. |
| R3-VULN-06 | Unvalidated `ReviewReport.status` | **Verified Fixed** | `AdminReportResolveView` validates `status` against `dict(ReviewReport.STATUS_CHOICES)`. |

---

## 3. Additional Verification Checks
- **SQL Injection:** Confirmed zero `.raw()`, `.extra()`, or raw `cursor.execute()` calls in `backend/`.
- **Frontend XSS:** Confirmed zero `dangerouslySetInnerHTML`, `eval()`, or `innerHTML` sinks in `frontend/src/`.
- **Transaction Integrity:** Confirmed `select_for_update()` and `transaction.atomic()` on OTP verification, subscription request creation, admin subscription request review, and admin delegation.
