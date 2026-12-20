from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from .models import Account, AuditEvent, LedgerEntry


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
        user = get_user_model().objects.get(username="new-user")
        self.assertTrue(AuditEvent.objects.filter(actor=user, event_type=AuditEvent.EventType.ACCOUNT_REGISTERED).exists())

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

    def test_login_rotates_token_for_valid_credentials(self):
        user = get_user_model().objects.create_user(username="login-user", password="StrongPass!2026")
        old_token = Token.objects.create(user=user)
        response = self.client.post("/api/v1/auth/token/", {
            "username": "login-user",
            "password": "StrongPass!2026",
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotEqual(response.data["token"], old_token.key)
        self.assertFalse(Token.objects.filter(pk=old_token.pk).exists())
        self.assertTrue(Token.objects.filter(user=user, key=response.data["token"]).exists())
        self.assertTrue(AuditEvent.objects.filter(actor=user, event_type=AuditEvent.EventType.LOGIN_SUCCEEDED).exists())

    def test_login_replaces_an_expired_token(self):
        user = get_user_model().objects.create_user(username="expired-login-user", password="StrongPass!2026")
        old_token = Token.objects.create(user=user)
        old_token.created = timezone.now() - timedelta(days=31)
        old_token.save(update_fields=["created"])

        response = self.client.post("/api/v1/auth/token/", {
            "username": user.username,
            "password": "StrongPass!2026",
        }, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotEqual(response.data["token"], old_token.key)
        self.assertFalse(Token.objects.filter(pk=old_token.pk).exists())
        self.assertTrue(Token.objects.filter(user=user, key=response.data["token"]).exists())

    def test_login_rejects_invalid_credentials(self):
        user = get_user_model().objects.create_user(username="wrong-password-user", password="StrongPass!2026")
        response = self.client.post("/api/v1/auth/token/", {
            "username": user.username,
            "password": "incorrect-password",
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Token.objects.filter(user=user).exists())

    def test_expired_token_is_rejected_and_revoked(self):
        user = get_user_model().objects.create_user(username="expired-user", password="StrongPass!2026")
        token = Token.objects.create(user=user)
        token.created = timezone.now() - timedelta(days=31)
        token.save(update_fields=["created"])
        self.client.credentials(HTTP_AUTHORIZATION="Token " + token.key)

        response = self.client.get("/api/v1/wallet/")

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertFalse(Token.objects.filter(pk=token.pk).exists())

    def test_logout_revokes_current_token(self):
        user = get_user_model().objects.create_user(username="logout-user", password="StrongPass!2026")
        token = Token.objects.create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION="Token " + token.key)

        response = self.client.post("/api/v1/auth/logout/")

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Token.objects.filter(pk=token.pk).exists())
        self.assertEqual(self.client.get("/api/v1/wallet/").status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertTrue(AuditEvent.objects.filter(actor=user, event_type=AuditEvent.EventType.LOGOUT_SUCCEEDED).exists())


class TransferApiTests(APITestCase):
    def setUp(self):
        user_model = get_user_model()
        sender = user_model.objects.create_user(username="api-sender", password="StrongPass!2026")
        recipient = user_model.objects.create_user(username="api-recipient", password="StrongPass!2026")
        self.sender = Account.objects.create(owner=sender, account_number="API-SENDER", balance=Decimal("30000.00"))
        self.recipient = Account.objects.create(owner=recipient, account_number="API-RECIPIENT", balance=Decimal("0.00"))
        token = Token.objects.create(user=sender)
        self.client.credentials(HTTP_AUTHORIZATION="Token " + token.key)

    def test_transfer_api_debits_and_credits_wallets(self):
        response = self.client.post(
            "/api/v1/transfers/",
            {"recipient_account": self.recipient.account_number, "amount": "7500.00", "narration": "Test transfer"},
            format="json",
            HTTP_IDEMPOTENCY_KEY="api-transfer-001",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.sender.refresh_from_db()
        self.recipient.refresh_from_db()
        self.assertEqual(self.sender.balance, Decimal("22500.00"))
        self.assertEqual(self.recipient.balance, Decimal("7500.00"))
        self.assertEqual(LedgerEntry.objects.count(), 2)

    def test_transfer_api_idempotent_retry_does_not_debit_twice(self):
        payload = {"recipient_account": self.recipient.account_number, "amount": "1250.00"}
        first = self.client.post(
            "/api/v1/transfers/", payload, format="json",
            HTTP_IDEMPOTENCY_KEY="api-retry-001",
        )
        second = self.client.post(
            "/api/v1/transfers/", payload, format="json",
            HTTP_IDEMPOTENCY_KEY="api-retry-001",
        )
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_200_OK)
        self.assertFalse(second.data["created"])
        self.sender.refresh_from_db()
        self.recipient.refresh_from_db()
        self.assertEqual(self.sender.balance, Decimal("28750.00"))
        self.assertEqual(self.recipient.balance, Decimal("1250.00"))
        self.assertEqual(LedgerEntry.objects.count(), 2)

    def test_transfer_api_rejects_idempotency_key_reuse_with_different_amount(self):
        headers = {"HTTP_IDEMPOTENCY_KEY": "api-conflict-001"}
        first = self.client.post(
            "/api/v1/transfers/",
            {"recipient_account": self.recipient.account_number, "amount": "100.00"},
            format="json", **headers,
        )
        second = self.client.post(
            "/api/v1/transfers/",
            {"recipient_account": self.recipient.account_number, "amount": "200.00"},
            format="json", **headers,
        )
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)

    def test_transfer_api_rejects_missing_idempotency_key(self):
        response = self.client.post(
            "/api/v1/transfers/",
            {"recipient_account": self.recipient.account_number, "amount": "100.00"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class AuditEventAdminApiTests(APITestCase):
    def setUp(self):
        user_model = get_user_model()
        self.staff_user = user_model.objects.create_user(
            username="audit-admin",
            password="StrongPass!2026",
            is_staff=True,
        )
        self.regular_user = user_model.objects.create_user(
            username="audit-member",
            password="StrongPass!2026",
        )
        self.event = AuditEvent.objects.create(
            actor=self.staff_user,
            event_type=AuditEvent.EventType.LOGIN_SUCCEEDED,
            metadata={"method": "password"},
        )

    def test_audit_endpoint_requires_staff_permission(self):
        token = Token.objects.create(user=self.regular_user)
        self.client.credentials(HTTP_AUTHORIZATION="Token " + token.key)

        response = self.client.get("/api/v1/admin/audit-events/")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_can_read_audit_events_without_secret_fields(self):
        token = Token.objects.create(user=self.staff_user)
        self.client.credentials(HTTP_AUTHORIZATION="Token " + token.key)

        response = self.client.get("/api/v1/admin/audit-events/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id"], self.event.pk)
        self.assertEqual(response.data[0]["event_type"], AuditEvent.EventType.LOGIN_SUCCEEDED)
        self.assertEqual(response.data[0]["actor_username"], self.staff_user.username)
        self.assertEqual(response.data[0]["metadata"], {"method": "password"})
        self.assertNotIn("token", response.data[0])
        self.assertNotIn("password", response.data[0])

    def test_audit_endpoint_validates_limit(self):
        token = Token.objects.create(user=self.staff_user)
        self.client.credentials(HTTP_AUTHORIZATION="Token " + token.key)

        for value in ("0", "201", "not-a-number"):
            with self.subTest(limit=value):
                response = self.client.get(f"/api/v1/admin/audit-events/?limit={value}")
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)



class WalletStatementExportApiTests(APITestCase):
    def setUp(self):
        user_model = get_user_model()
        sender = user_model.objects.create_user(username="statement-sender", password="StrongPass!2026")
        recipient = user_model.objects.create_user(username="statement-recipient", password="StrongPass!2026")
        unrelated = user_model.objects.create_user(username="statement-unrelated", password="StrongPass!2026")
        self.sender = Account.objects.create(owner=sender, account_number="STATEMENT-SENDER", balance=Decimal("5000.00"))
        self.recipient = Account.objects.create(owner=recipient, account_number="STATEMENT-RECIPIENT", balance=Decimal("0.00"))
        self.unrelated = Account.objects.create(owner=unrelated, account_number="STATEMENT-UNRELATED", balance=Decimal("0.00"))
        self.sender_token = Token.objects.create(user=sender)
        self.recipient_token = Token.objects.create(user=recipient)

    def test_statement_is_private_and_sanitizes_formula_like_narration(self):
        self.client.credentials(HTTP_AUTHORIZATION="Token " + self.sender_token.key)
        transfer = self.client.post(
            "/api/v1/transfers/",
            {
                "recipient_account": self.recipient.account_number,
                "amount": "250.00",
                "narration": "=HYPERLINK(\"https://example.test\",\"open\")",
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY="statement-csv-security-001",
        )
        self.assertEqual(transfer.status_code, status.HTTP_201_CREATED)
        reference = transfer.data["transfer"]["reference"]
        unrelated_transfer = self.client.post(
            "/api/v1/transfers/",
            {"recipient_account": self.unrelated.account_number, "amount": "100.00"},
            format="json",
            HTTP_IDEMPOTENCY_KEY="statement-csv-unrelated-002",
        )
        self.assertEqual(unrelated_transfer.status_code, status.HTTP_201_CREATED)
        unrelated_reference = unrelated_transfer.data["transfer"]["reference"]

        response = self.client.get("/api/v1/transfers/export/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("private, no-store", response["Cache-Control"])
        self.assertIn("attachment;", response["Content-Disposition"])
        csv_content = b"".join(response.streaming_content).decode("utf-8")
        self.assertIn(reference, csv_content)
        self.assertIn("'=HYPERLINK(", csv_content)
        self.assertNotIn("\n=HYPERLINK(", csv_content)

        self.client.credentials(HTTP_AUTHORIZATION="Token " + self.recipient_token.key)
        recipient_response = self.client.get("/api/v1/transfers/export/")
        recipient_csv = b"".join(recipient_response.streaming_content).decode("utf-8")
        self.assertIn(reference, recipient_csv)
        self.assertNotIn(unrelated_reference, recipient_csv)
