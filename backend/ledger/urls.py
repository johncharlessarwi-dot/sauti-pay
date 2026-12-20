from django.urls import path

from .views import AuditEventListView, TransferListCreateView, WalletStatementExportView, WalletView

urlpatterns = [
    path("wallet/", WalletView.as_view(), name="wallet"),
    path("transfers/export/", WalletStatementExportView.as_view(), name="wallet-statement-export"),\n    path("transfers/", TransferListCreateView.as_view(), name="transfers"),
    path("admin/audit-events/", AuditEventListView.as_view(), name="audit-events"),
]
