from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import secrets

from django.core.exceptions import ValidationError
from django.db import connection, transaction

from .models import Account, AuditEvent, LedgerEntry, Transfer


CENT = Decimal("0.01")


def _money(value):
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValidationError("Amount must be a valid decimal number.")
    if not amount.is_finite() or amount <= 0:
        raise ValidationError("Amount must be greater than zero.")
    if amount != amount.quantize(CENT, rounding=ROUND_HALF_UP):
        raise ValidationError("Amount cannot have more than two decimal places.")
    if amount > Decimal("9999999999.99"):
        raise ValidationError("Amount exceeds the permitted limit.")
    return amount


@transaction.atomic
def create_sandbox_transfer(*, sender_id, recipient_number, amount, idempotency_key, narration=""):
    """Move demo wallet balances atomically. This never contacts a payment rail."""
    if not isinstance(idempotency_key, str) or not idempotency_key.strip() or len(idempotency_key) > 80:
        raise ValidationError("A valid idempotency key is required.")
    amount = _money(amount)
    if not isinstance(recipient_number, str) or not recipient_number.strip():
        raise ValidationError("Recipient account number is required.")

    # Account row locks alone do not serialize the same key when concurrent
    # requests target different accounts. A transaction-scoped PostgreSQL
    # advisory lock makes the idempotency key the serialization boundary.
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
            [idempotency_key],
        )

    existing = Transfer.objects.filter(idempotency_key=idempotency_key).first()
    if existing:
        if existing.sender_id != sender_id or existing.recipient.account_number != recipient_number or existing.amount != amount:
            raise ValidationError("Idempotency key was already used for a different request.")
        return existing, False

    try:
        recipient = Account.objects.get(account_number=recipient_number.strip())
    except Account.DoesNotExist:
        raise ValidationError("Recipient account was not found.")

    account_ids = sorted({sender_id, recipient.pk})
    locked = {
        account.pk: account
        for account in Account.objects.select_for_update().filter(pk__in=account_ids).order_by("pk")
    }
    sender = locked.get(sender_id)
    recipient = locked.get(recipient.pk)
    # Re-check after acquiring account locks to keep the retry path explicit.
    existing = Transfer.objects.filter(idempotency_key=idempotency_key).first()
    if existing:
        if existing.sender_id != sender_id or existing.recipient_id != recipient.pk or existing.amount != amount:
            raise ValidationError("Idempotency key was already used for a different request.")
        return existing, False
    if sender is None:
        raise ValidationError("Sender account was not found.")
    if sender.pk == recipient.pk:
        raise ValidationError("You cannot transfer money to the same account.")
    if sender.status != Account.Status.ACTIVE or recipient.status != Account.Status.ACTIVE:
        raise ValidationError("Both accounts must be active.")
    if sender.currency != recipient.currency or sender.currency != "TZS":
        raise ValidationError("Only matching TZS accounts are supported.")
    if sender.balance < amount:
        raise ValidationError("Insufficient balance.")

    sender.balance -= amount
    recipient.balance += amount
    sender.save(update_fields=["balance", "updated_at"])
    recipient.save(update_fields=["balance", "updated_at"])
    transfer = Transfer.objects.create(
        sender=sender,
        recipient=recipient,
        amount=amount,
        currency="TZS",
        idempotency_key=idempotency_key,
        reference="SP" + secrets.token_hex(10).upper(),
        narration=(narration or "").strip()[:140],
    )
    LedgerEntry.objects.bulk_create([
        LedgerEntry(transfer=transfer, account=sender, direction=LedgerEntry.Direction.DEBIT,
                    amount=amount, balance_after=sender.balance),
        LedgerEntry(transfer=transfer, account=recipient, direction=LedgerEntry.Direction.CREDIT,
                    amount=amount, balance_after=recipient.balance),
    ])
    AuditEvent.objects.create(
        actor=sender.owner,
        transfer=transfer,
        event_type=AuditEvent.EventType.TRANSFER_COMPLETED,
        metadata={
            "reference": transfer.reference,
            "currency": transfer.currency,
            "amount": str(transfer.amount),
            "sender_account": sender.account_number,
            "recipient_account": recipient.account_number,
        },
    )
    return transfer, True
