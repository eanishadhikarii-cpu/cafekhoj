from django.urls import path
from .views import (
    BusinessClaimCreateListView, BusinessDashboardView, PromotionListCreateView, PromotionDetailView,
    SubscriptionPlanListView, SubscriptionInquiryView, CafeSubscriptionStatusView,
    AdminSubscriptionVerifyView, AdminDashboardView,
    AdminClaimReviewView, AdminReviewModerationView, AdminReportsListView,
    AdminReportResolveView, AdminCSVImportView,
    CafeEntitlementsView, BusinessAdvancedAnalyticsView,
    OwnerSubscriptionRequestCreateView, OwnerCancellationRequestView,
    NotificationListView, NotificationMarkReadView, NotificationMarkAllReadView,
    AdminSubscriptionOverviewView, AdminPlanListCreateView, AdminPlanDetailView,
    AdminAssignSubscriptionView, AdminSubscriptionActionView,
    AdminSubscriptionRequestListView, AdminSubscriptionRequestReviewView,
    AdminSubscriptionHistoryListView,
)
from .directory_views import (
    AdminDirectoryOverviewView, AdminDirectoryBusinessListCreateView,
    AdminDirectoryBusinessDetailView, AdminDirectoryStatusTransitionView,
    AdminDirectoryHistoryView, AdminDirectoryMergeView,
    AdminDirectoryBulkStatusView, AdminDirectoryCSVExportView,
    AdminDirectoryCSVTemplateView,
)

urlpatterns = [
    # Business Owner Portal
    path('business-claims/', BusinessClaimCreateListView.as_view(), name='business-claims'),
    path('business/dashboard/', BusinessDashboardView.as_view(), name='business-dashboard'),
    path('business/analytics/advanced/', BusinessAdvancedAnalyticsView.as_view(), name='business-advanced-analytics'),
    path('business/promotions/', PromotionListCreateView.as_view(), name='business-promotions'),
    path('business/promotions/<int:pk>/', PromotionDetailView.as_view(), name='business-promotion-detail'),
    path('cafes/<int:cafe_id>/entitlements/', CafeEntitlementsView.as_view(), name='cafe-entitlements'),
    path('subscription-plans/', SubscriptionPlanListView.as_view(), name='subscription-plans'),
    path('subscriptions/inquire/', SubscriptionInquiryView.as_view(), name='subscriptions-inquire'),
    path('subscriptions/status/', CafeSubscriptionStatusView.as_view(), name='subscriptions-status'),
    path('subscriptions/request/', OwnerSubscriptionRequestCreateView.as_view(), name='subscriptions-request'),
    path('subscriptions/cancel-request/', OwnerCancellationRequestView.as_view(), name='subscriptions-cancel-request'),

    # Centralized Notifications (Owner & Admin)
    path('notifications/', NotificationListView.as_view(), name='notifications-list'),
    path('notifications/<int:pk>/read/', NotificationMarkReadView.as_view(), name='notifications-mark-read'),
    path('notifications/read-all/', NotificationMarkAllReadView.as_view(), name='notifications-read-all'),

    # Admin Portal
    path('admin-api/dashboard/', AdminDashboardView.as_view(), name='admin-api-dashboard'),
    path('admin-api/claims/<int:pk>/review/', AdminClaimReviewView.as_view(), name='admin-api-claim-review'),
    path('admin-api/reviews/<int:pk>/moderate/', AdminReviewModerationView.as_view(), name='admin-api-review-moderate'),
    path('admin-api/reports/', AdminReportsListView.as_view(), name='admin-api-reports'),
    path('admin-api/reports/<int:pk>/resolve/', AdminReportResolveView.as_view(), name='admin-api-report-resolve'),
    path('admin-api/import/', AdminCSVImportView.as_view(), name='admin-api-import'),

    # Admin Subscription & Privilege Management
    path('admin-api/subscriptions/overview/', AdminSubscriptionOverviewView.as_view(), name='admin-sub-overview'),
    path('admin-api/subscriptions/plans/', AdminPlanListCreateView.as_view(), name='admin-sub-plans'),
    path('admin-api/subscriptions/plans/<int:pk>/', AdminPlanDetailView.as_view(), name='admin-sub-plan-detail'),
    path('admin-api/subscriptions/assign/', AdminAssignSubscriptionView.as_view(), name='admin-sub-assign'),
    path('admin-api/subscriptions/<int:pk>/action/', AdminSubscriptionActionView.as_view(), name='admin-sub-action'),
    path('admin-api/subscriptions/<int:pk>/verify/', AdminSubscriptionVerifyView.as_view(), name='admin-api-subscription-verify'),
    path('admin-api/subscriptions/requests/', AdminSubscriptionRequestListView.as_view(), name='admin-sub-requests'),
    path('admin-api/subscriptions/requests/<int:pk>/review/', AdminSubscriptionRequestReviewView.as_view(), name='admin-sub-request-review'),
    path('admin-api/subscriptions/history/', AdminSubscriptionHistoryListView.as_view(), name='admin-sub-history'),

    # Master Business Directory (Admin)
    path('admin-api/directory/overview/', AdminDirectoryOverviewView.as_view(), name='admin-dir-overview'),
    path('admin-api/directory/businesses/', AdminDirectoryBusinessListCreateView.as_view(), name='admin-dir-businesses'),
    path('admin-api/directory/businesses/<int:pk>/', AdminDirectoryBusinessDetailView.as_view(), name='admin-dir-business-detail'),
    path('admin-api/directory/businesses/<int:pk>/status/', AdminDirectoryStatusTransitionView.as_view(), name='admin-dir-business-status'),
    path('admin-api/directory/businesses/<int:pk>/history/', AdminDirectoryHistoryView.as_view(), name='admin-dir-business-history'),
    path('admin-api/directory/businesses/<int:pk>/merge/', AdminDirectoryMergeView.as_view(), name='admin-dir-business-merge'),
    path('admin-api/directory/bulk-status/', AdminDirectoryBulkStatusView.as_view(), name='admin-dir-bulk-status'),
    path('admin-api/directory/export-csv/', AdminDirectoryCSVExportView.as_view(), name='admin-dir-export-csv'),
    path('admin-api/directory/csv-template/', AdminDirectoryCSVTemplateView.as_view(), name='admin-dir-csv-template'),
]
