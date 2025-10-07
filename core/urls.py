from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from . import views
from . import ai_views

urlpatterns = [
    # Authentication
    path("login/", views.custom_login, name="login"),
    path("logout/", views.custom_logout, name="logout"),
    path("register/", views.register, name="register"),
    path("profile/", views.profile, name="profile"),
    
    # Dashboard
    path("", views.dashboard, name="dashboard"),
    
    # AI Routes
    path("ai/", ai_views.ai_dashboard, name="ai_dashboard"),
    path("ai/chat/", ai_views.ai_chat_assistant, name="ai_chat"),
    path("ai/chat/api/", ai_views.ai_chat_api, name="ai_chat_api"),
    path("ai/recommendations/", ai_views.ai_item_recommendations, name="ai_recommendations"),
    path("ai/predictions/", ai_views.ai_payment_predictions, name="ai_predictions"),
    path("ai/report/<str:report_type>/", ai_views.ai_business_report, name="ai_report"),
    path("ai/customer/<int:customer_id>/insights/", ai_views.customer_ai_insights, name="customer_ai_insights"),
    
    # Invoices
    path("invoices/", views.invoice_list, name="invoice_list"),
    path("invoices/<int:pk>/", views.invoice_view, name="invoice_view"),
    path("invoices/<int:pk>/pdf/", views.invoice_pdf_view, name="invoice_pdf"),
    path("invoices/<int:pk>/edit/", views.invoice_edit, name="invoice_edit"),
    path("invoices/<int:pk>/delete/", views.InvoiceDeleteView.as_view(), name="invoice_delete"),
    path("create/", views.create_invoice, name="create_invoice"),

    # PDF Upload URLs
    path("invoices/upload-pdf/", views.upload_pdf_invoice, name="upload_pdf"),
    path("invoices/bulk-upload-pdf/", views.bulk_upload_pdf, name="bulk_upload_pdf"),
    path("invoices/uploaded/", views.uploaded_invoices_list, name="uploaded_invoices"),
    path("invoices/<int:pk>/view-pdf/", views.view_uploaded_pdf, name="view_uploaded_pdf"),

    # Payment URLs
    path("invoices/<int:pk>/payment/", views.record_payment, name="record_payment"),
    path("invoices/<int:pk>/payment-history/", views.payment_history, name="payment_history"),
    path("reports/payments/", views.payment_reports, name="payment_reports"),

    # Customers
    path("customers/", views.CustomerListView.as_view(), name="customer_list"),
    path("customers/add/", views.CustomerCreateView.as_view(), name="customer_add"),
    path("customers/<int:pk>/edit/", views.CustomerUpdateView.as_view(), name="customer_edit"),
    path("customers/<int:pk>/delete/", views.CustomerDeleteView.as_view(), name="customer_delete"),

    # Items
    path("items/", views.ItemListView.as_view(), name="item_list"),
    path("items/add/", views.ItemCreateView.as_view(), name="item_add"),
    path("items/<int:pk>/edit/", views.ItemUpdateView.as_view(), name="item_edit"),
    path("items/<int:pk>/delete/", views.ItemDeleteView.as_view(), name="item_delete"),
    path("items/bulk/", views.bulk_item_management, name="bulk_item_management"),
    path("items/bulk-upload/", views.bulk_item_upload, name="bulk_item_upload"),

    # Analytics & Reports
    path("analytics/customers/", views.customer_analytics, name="customer_analytics"),
    path("analytics/items/", views.item_analytics, name="item_analytics"),
    path("reports/sales/", views.sales_reports, name="sales_reports"),

    # API Endpoints
    path("api/sales-data/", views.api_sales_data, name="api_sales_data"),
    path("api/top-items/", views.api_top_items, name="api_top_items"),
    path("api/items/<int:item_id>/", views.api_item_detail, name="api_item_detail"),
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)