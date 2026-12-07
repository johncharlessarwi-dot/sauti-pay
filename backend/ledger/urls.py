from django.urls import path

from .views import TransferListCreateView, WalletView

urlpatterns = [
    path("wallet/", WalletView.as_view(), name="wallet"),
    path("transfers/", TransferListCreateView.as_view(), name="transfers"),
]
