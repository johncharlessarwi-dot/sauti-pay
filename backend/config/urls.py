from django.urls import include, path
from rest_framework.authtoken.views import obtain_auth_token

from ledger.views import RegisterView

urlpatterns = [
    path("api/v1/", include("health.urls")),
    path("api/v1/", include("ledger.urls")),
    path("api/v1/auth/token/", obtain_auth_token, name="api-token-auth"),
    path("api/v1/auth/register/", RegisterView.as_view(), name="register"),
]
