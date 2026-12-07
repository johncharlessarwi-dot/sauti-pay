from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase
from rest_framework import status

from .models import Account


class RegistrationApiTests(APITestCase):
    def test_registration_creates_user_wallet_and_token(self):
        response = self.client.post("/api/v1/auth/register/", {
            "username": "new-user",
            "email": "new-user@example.test",
            "password": "StrongPass!2026",
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data["token"])
        self.assertEqual(response.data["wallet"]["currency"], "TZS")
        self.assertEqual(Account.objects.count(), 1)
        self.assertTrue(get_user_model().objects.filter(username="new-user").exists())

    def test_registration_rejects_weak_password(self):
        response = self.client.post("/api/v1/auth/register/", {
            "username": "weak-user",
            "email": "weak@example.test",
            "password": "1234567890",
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Account.objects.count(), 0)

    def test_wallet_endpoint_requires_token_authentication(self):
        response = self.client.get("/api/v1/wallet/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_registered_token_can_read_wallet(self):
        registration = self.client.post("/api/v1/auth/register/", {
            "username": "wallet-user",
            "email": "wallet@example.test",
            "password": "StrongPass!2026",
        }, format="json")
        self.client.credentials(HTTP_AUTHORIZATION="Token " + registration.data["token"])
        response = self.client.get("/api/v1/wallet/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["balance"], "0.00")
        self.assertEqual(response.data["mode"], "sandbox")
