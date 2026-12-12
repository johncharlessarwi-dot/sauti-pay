import json
from decimal import Decimal
from io import StringIO

from django.core.management import call_command, CommandError

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection
from django.test import TestCase, override_settings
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

    @override_settings(REST_FRAMEWORK={"DEFAULT_THROTTLE_RATES": {"transfer_create": "1/min"}})
    def test_transfer_creation_has_a_dedicated_per_user_rate_limit(self):
        cache.clear()
        first = self.client.post(
            "/api/v1/transfers/",
            {"recipient_account": self.recipient.account_number, "amount": "100.00"},
            format="json",
            HTTP_IDEMPOTENCY_KEY="throttle-transfer-1",
        )
        second = self.client.post(
            "/api/v1/transfers/",
            {"recipient_account": self.recipient.account_number, "amount": "100.00"},
            format="json",
            HTTP_IDEMPOTENCY_KEY="throttle-transfer-2",
        )

        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 429)
        self.sender.refresh_from_db()
        self.assertEqual(self.sender.balance, Decimal("4900.00"))
        self.assertEqual(Transfer.objects.count(), 1)
