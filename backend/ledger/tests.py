import csv
import json
from decimal import Decimal
from io import StringIO

from django.core.management import call_command, CommandError

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection
from django.test import TestCase
from django.core.cache import cache
from rest_framework.test import APIClient
from django.test.utils import CaptureQueriesContext

from .models import Account, AuditEvent, LedgerEntry, Transfer
from .services import create_sandbox_transfer


class SandboxTransferTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.sender_user = user_model.objects.create_user(username="sender", password="test-pass-123")
        self.recipient_user = user_model.objects.create_user(username="recipient", password="test-pass-123")
        self.sender = Account.objects.create(owner=self.sender_user, account_number="SP100001", balance=Decimal("50000.00"))
        self.recipient = Account.objects.create(owner=self.recipient_user, account_number="SP100002", balance=Decimal("1000.00"))

    def transfer(self, **overrides):
        args = {
            "sender_id": self.sender.pk,
            "recipient_number": self.recipient.account_number,
            "amount": "1250.50",
            "idempotency_key": "request-001",
            "narration": "School fees",
        }
        args.update(overrides)
        return create_sandbox_transfer(**args)

    def test_transfer_updates_both_balances_and_creates_record(self):
        transfer, created = self.transfer()
        self.sender.refresh_from_db()
        self.recipient.refresh_from_db()
        self.assertTrue(created)
        self.assertEqual(transfer.amount, Decimal("1250.50"))
        self.assertEqual(self.sender.balance, Decimal("48749.50"))
        self.assertEqual(self.recipient.balance, Decimal("2250.50"))
        self.assertEqual(self.sender.opening_balance, Decimal("50000.00"))
        self.assertEqual(self.recipient.opening_balance, Decimal("1000.00"))
        self.assertEqual(Transfer.objects.count(), 1)
        self.assertEqual(LedgerEntry.objects.filter(transfer=transfer).count(), 2)
        audit = AuditEvent.objects.get(transfer=transfer)
        self.assertEqual(audit.actor, self.sender_user)
        self.assertEqual(audit.event_type, AuditEvent.EventType.TRANSFER_COMPLETED)
        self.assertEqual(audit.metadata["reference"], transfer.reference)
        self.assertEqual(sum((entry.amount if entry.direction == LedgerEntry.Direction.CREDIT else -entry.amount) for entry in LedgerEntry.objects.filter(transfer=transfer)), Decimal("0.00"))

    def test_opening_balances_are_immutable(self):
        self.sender.opening_balance = Decimal("1.00")
        with self.assertRaises(ValidationError):
            self.sender.save()
        with self.assertRaises(ValidationError):
            Account.objects.filter(pk=self.sender.pk).update(opening_balance=Decimal("1.00"))

    def test_ledger_entries_are_immutable(self):
        transfer, _ = self.transfer()
        entry = LedgerEntry.objects.filter(transfer=transfer, direction=LedgerEntry.Direction.DEBIT).get()
        entry.amount = Decimal("1.00")
        with self.assertRaises(ValidationError):
            entry.save()
        with self.assertRaises(ValidationError):
            entry.delete()
        with self.assertRaises(ValidationError):
            LedgerEntry.objects.filter(pk=entry.pk).update(amount=Decimal("2.00"))
        with self.assertRaises(ValidationError):
            LedgerEntry.objects.filter(pk=entry.pk).delete()

    def test_audit_events_are_immutable(self):
        transfer, _ = self.transfer()
        event = AuditEvent.objects.get(transfer=transfer)
        event.metadata = {"tampered": True}
        with self.assertRaises(ValidationError):
            event.save()
        with self.assertRaises(ValidationError):
            event.delete()
        with self.assertRaises(ValidationError):
            AuditEvent.objects.filter(pk=event.pk).update(metadata={"tampered": True})
        with self.assertRaises(ValidationError):
            AuditEvent.objects.filter(pk=event.pk).delete()

    def test_same_idempotency_key_does_not_debit_twice(self):
        first, created = self.transfer()
        second, created_again = self.transfer()
        self.sender.refresh_from_db()
        self.assertTrue(created)
        self.assertFalse(created_again)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(self.sender.balance, Decimal("48749.50"))
        self.assertEqual(Transfer.objects.count(), 1)

    def test_idempotency_key_cannot_be_reused_for_different_amount(self):
        self.transfer()
        with self.assertRaises(ValidationError):
            self.transfer(amount="2000.00")

    def test_idempotency_key_is_reserved_across_different_senders(self):
        self.transfer()
        other_user = get_user_model().objects.create_user(username="other-sender", password="test-pass-123")
        other_sender = Account.objects.create(
            owner=other_user,
            account_number="SP100003",
            balance=Decimal("5000.00"),
        )
        with self.assertRaises(ValidationError):
            create_sandbox_transfer(
                sender_id=other_sender.pk,
                recipient_number=self.recipient.account_number,
                amount="1250.50",
                idempotency_key="request-001",
            )
        other_sender.refresh_from_db()
        self.assertEqual(other_sender.balance, Decimal("5000.00"))
        self.assertEqual(Transfer.objects.count(), 1)

    def test_idempotency_key_lock_is_acquired_in_database(self):
        with CaptureQueriesContext(connection) as queries:
            self.transfer(idempotency_key="lock-query-check")
        self.assertTrue(
            any("pg_advisory_xact_lock" in query["sql"] for query in queries.captured_queries)
        )

    def test_insufficient_funds_leave_balances_unchanged(self):
        with self.assertRaises(ValidationError):
            self.transfer(amount="90000.00")
        self.sender.refresh_from_db()
        self.recipient.refresh_from_db()
        self.assertEqual(self.sender.balance, Decimal("50000.00"))
        self.assertEqual(self.recipient.balance, Decimal("1000.00"))
        self.assertEqual(Transfer.objects.count(), 0)

    def test_rejects_zero_negative_and_fractional_cent_amounts(self):
        for amount in ("0", "-1", "1.001", "NaN"):
            with self.subTest(amount=amount), self.assertRaises(ValidationError):
                self.transfer(amount=amount)

    def test_rejects_inactive_recipient(self):
        self.recipient.status = Account.Status.FROZEN
        self.recipient.save(update_fields=["status"])
        with self.assertRaises(ValidationError):
            self.transfer()
        self.sender.refresh_from_db()
        self.assertEqual(self.sender.balance, Decimal("50000.00"))

    def test_rejects_self_transfer(self):
        with self.assertRaises(ValidationError):
            self.transfer(recipient_number=self.sender.account_number)

    def test_rejects_missing_idempotency_key(self):
        with self.assertRaises(ValidationError):
            self.transfer(idempotency_key=" ")

    def test_reconciliation_command_accepts_a_balanced_transfer(self):
        self.transfer()
        output = StringIO()

        call_command("reconcile_ledger", "--fail-on-issues", stdout=output)

        report = json.loads(output.getvalue())
        self.assertEqual(report["status"], "ok")
        self.assertEqual(report["checked_transfers"], 1)
        self.assertEqual(report["issues"], [])

    def test_reconciliation_command_detects_account_balance_drift(self):
        self.transfer()
        Account.objects.filter(pk=self.sender.pk).update(balance=Decimal("1.00"))
        output = StringIO()

        with self.assertRaises(CommandError):
            call_command("reconcile_ledger", "--fail-on-issues", stdout=output)

        report = json.loads(output.getvalue())
        self.assertEqual(report["status"], "failed")
        self.assertTrue(any(
            issue["type"] == "account_balance_mismatch"
            and issue["account_number"] == self.sender.account_number
            for issue in report["issues"]
        ))

    def test_reconciliation_uses_opening_balances_as_baseline(self):
        output = StringIO()

        call_command("reconcile_ledger", "--fail-on-issues", stdout=output)

        report = json.loads(output.getvalue())
        self.assertEqual(report["status"], "ok")
        self.assertEqual(report["warnings"], [])
        self.assertEqual(report["issues"], [])
        self.assertEqual(report["reconciliation_basis"], "opening_balance_plus_credits_minus_debits")



class TransferCreationThrottleTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.sender_user = user_model.objects.create_user(username="throttle-sender", password="test-pass-123")
        recipient_user = user_model.objects.create_user(username="throttle-recipient", password="test-pass-123")
        self.sender = Account.objects.create(owner=self.sender_user, account_number="SPTHROTTLE1", balance=Decimal("5000.00"))
        self.recipient = Account.objects.create(owner=recipient_user, account_number="SPTHROTTLE2", balance=Decimal("0.00"))
        self.client = APIClient()
        self.client.force_authenticate(user=self.sender_user)

    def test_transfer_creation_has_a_dedicated_per_user_rate_limit(self):
        cache.clear()
        responses = [
            self.client.post(
                "/api/v1/transfers/",
                {"recipient_account": self.recipient.account_number, "amount": "100.00"},
                format="json",
                HTTP_IDEMPOTENCY_KEY=f"throttle-transfer-{attempt}",
            )
            for attempt in range(1, 12)
        ]

        self.assertEqual([response.status_code for response in responses], [201] * 10 + [429])
        self.sender.refresh_from_db()
        self.assertEqual(self.sender.balance, Decimal("4000.00"))
        self.assertEqual(Transfer.objects.count(), 10)


class WalletStatementExportTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(username="statement-owner", password="test-pass-123")
        self.counterparty = user_model.objects.create_user(username="statement-counterparty", password="test-pass-123")
        self.other_sender = user_model.objects.create_user(username="statement-other-sender", password="test-pass-123")
        self.other_recipient = user_model.objects.create_user(username="statement-other-recipient", password="test-pass-123")
        self.wallet = Account.objects.create(owner=self.owner, account_number="SPSTATEMENT1", balance=Decimal("1000.00"))
        self.counterparty_wallet = Account.objects.create(owner=self.counterparty, account_number="SPSTATEMENT2", balance=Decimal("0.00"))
        self.other_sender_wallet = Account.objects.create(owner=self.other_sender, account_number="SPSTATEMENT3", balance=Decimal("500.00"))
        self.other_recipient_wallet = Account.objects.create(owner=self.other_recipient, account_number="SPSTATEMENT4", balance=Decimal("0.00"))
        self.client = APIClient()
        self.client.force_authenticate(user=self.owner)

    def create_transfer(self, sender, recipient, key, narration=""):
        return create_sandbox_transfer(
            sender_id=sender.pk,
            recipient_number=recipient.account_number,
            amount="25.00",
            idempotency_key=key,
            narration=narration,
        )[0]

    def test_export_contains_only_the_authenticated_wallet_activity(self):
        outgoing = self.create_transfer(
            self.wallet, self.counterparty_wallet, "statement-outgoing",
            narration='=HYPERLINK("https://example.invalid")',
        )
        incoming = self.create_transfer(
            self.other_sender_wallet, self.wallet, "statement-incoming",
            narration="Salary",
        )
        self.create_transfer(
            self.other_sender_wallet, self.other_recipient_wallet, "statement-unrelated",
            narration="Private transfer",
        )

        response = self.client.get("/api/v1/transfers/export/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("attachment;", response["Content-Disposition"])
        self.assertEqual(response["Cache-Control"], "private, no-store")
        content = b"".join(response.streaming_content).decode("utf-8")
        records = list(csv.DictReader(StringIO(content)))

        self.assertEqual({row["reference"] for row in records}, {outgoing.reference, incoming.reference})
        by_reference = {row["reference"]: row for row in records}
        self.assertEqual(by_reference[outgoing.reference]["direction"], "debit")
        self.assertEqual(by_reference[outgoing.reference]["counterparty_account"], self.counterparty_wallet.account_number)
        self.assertEqual(by_reference[outgoing.reference]["narration"], "'=HYPERLINK(\"https://example.invalid\")")
        self.assertEqual(by_reference[incoming.reference]["direction"], "credit")
        self.assertEqual(by_reference[incoming.reference]["counterparty_account"], self.other_sender_wallet.account_number)

    def test_export_requires_authentication(self):
        response = APIClient().get("/api/v1/transfers/export/")
        self.assertEqual(response.status_code, 401)

    def test_export_returns_not_found_when_user_has_no_wallet(self):
        user = get_user_model().objects.create_user(username="statement-no-wallet", password="test-pass-123")
        self.client.force_authenticate(user=user)
        response = self.client.get("/api/v1/transfers/export/")
        self.assertEqual(response.status_code, 404)


    def test_export_has_a_dedicated_per_user_rate_limit(self):
        cache.clear()
        responses = [
            self.client.get("/api/v1/transfers/export/")
            for _ in range(6)
        ]

        self.assertEqual([response.status_code for response in responses], [200] * 5 + [429])


    def test_export_throttle_is_isolated_per_user(self):
        cache.clear()
        for _ in range(5):
            self.assertEqual(self.client.get("/api/v1/transfers/export/").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/transfers/export/").status_code, 429)

        other_user = get_user_model().objects.create_user(
            username="statement-other-exporter",
            password="test-pass-123",
        )
        Account.objects.create(
            owner=other_user,
            account_number="SPEXPORTOTHER1",
            balance=Decimal("0.00"),
        )
        other_client = APIClient()
        other_client.force_authenticate(user=other_user)

        self.assertEqual(other_client.get("/api/v1/transfers/export/").status_code, 200)
