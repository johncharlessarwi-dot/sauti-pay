from django.urls import include, path

from ledger.views import LoginView, LogoutView, RegisterView

urlpatterns = [
    path("api/v1/", include("health.urls")),
    path("api/v1/", include("ledger.urls")),
    path("api/v1/auth/token/", LoginView.as_view(), name="api-token-auth"),
    path("api/v1/auth/logout/", LogoutView.as_view(), name="api-token-logout"),
    path("api/v1/auth/register/", RegisterView.as_view(), name="register"),
]
