from django.urls import path

from .views import AuditEventListView, TransferListCreateView, WalletView

urlpatterns = [
    path("wallet/", WalletView.as_view(), name="wallet"),
    path("transfers/", TransferListCreateView.as_view(), name="transfers"),
    path("admin/audit-events/", AuditEventListView.as_view(), name="audit-events"),
]
