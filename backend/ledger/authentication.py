from datetime import timedelta

from django.utils import timezone
from rest_framework.authentication import TokenAuthentication
from rest_framework.exceptions import AuthenticationFailed


TOKEN_LIFETIME = timedelta(days=30)


class ExpiringTokenAuthentication(TokenAuthentication):
    """DRF token authentication with a fixed 30-day lifetime."""

    def authenticate_credentials(self, key):
        user, token = super().authenticate_credentials(key)
        if token.created <= timezone.now() - TOKEN_LIFETIME:
            token.delete()
            raise AuthenticationFailed("Session expired. Please sign in again.")
        return user, token
