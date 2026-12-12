import uuid

from django.core.exceptions import ValidationError

from django.conf import settings
from django.db import models
from django.db.models import Q


class AccountQuerySet(models.QuerySet):
    def update(self, **kwargs):
        if "opening_balance" in kwargs:
            raise ValidationError("Opening balances are immutable.")
        return super().update(**kwargs)


class Account(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        FROZEN = "frozen", "Frozen"
        CLOSED = "closed", "Closed"

    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="wallet")
    account_number = models.CharField(max_length=24, unique=True)
    balance = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    opening_balance = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    currency = models.CharField(max_length=3, default="TZS")
    objects = AccountQuerySet.as_manager()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(balance__gte=0), name="ledger_account_balance_nonnegative"),
            models.CheckConstraint(condition=Q(opening_balance__gte=0), name="ledger_account_opening_balance_nonnegative"),
            models.CheckConstraint(condition=Q(currency="TZS"), name="ledger_account_currency_tzs"),
        ]

    def save(self, *args, **kwargs):
        if self._state.adding:
            if self.opening_balance == 0 and self.balance != 0:
                self.opening_balance = self.balance
        else:
            existing_opening_balance = type(self).objects.filter(pk=self.pk).values_list("opening_balance", flat=True).first()
            if existing_opening_balance is not None and existing_opening_balance != self.opening_balance:
                raise ValidationError("Opening balances are immutable.")
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.account_number} ({self.currency})"


class Transfer(models.Model):
    class Status(models.TextChoices):
        COMPLETED = "completed", "Completed"
        REVERSED = "reversed", "Reversed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sender = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="sent_transfers")
    recipient = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="received_transfers")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="TZS")
    idempotency_key = models.CharField(max_length=80, unique=True)
    reference = models.CharField(max_length=32, unique=True)
    narration = models.CharField(max_length=140, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.COMPLETED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="ledger_transfer_amount_positive"),
            models.CheckConstraint(condition=~Q(sender=models.F("recipient")), name="ledger_transfer_distinct_accounts"),
            models.CheckConstraint(condition=Q(currency="TZS"), name="ledger_transfer_currency_tzs"),
        ]

    def __str__(self):
        return f"{self.reference}: {self.amount} {self.currency}"


class LedgerEntryQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ValidationError("Ledger entries are immutable.")

    def delete(self):
        raise ValidationError("Ledger entries cannot be deleted.")


class LedgerEntry(models.Model):
    class Direction(models.TextChoices):
        DEBIT = "debit", "Debit"
        CREDIT = "credit", "Credit"

    transfer = models.ForeignKey(Transfer, on_delete=models.PROTECT, related_name="entries")
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="ledger_entries")
    direction = models.CharField(max_length=6, choices=Direction.choices)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    balance_after = models.DecimalField(max_digits=14, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = LedgerEntryQuerySet.as_manager()

    class Meta:
        ordering = ["created_at", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["transfer", "account"], name="ledger_entry_transfer_account_unique"),
            models.CheckConstraint(condition=Q(amount__gt=0), name="ledger_entry_amount_positive"),
            models.CheckConstraint(condition=Q(balance_after__gte=0), name="ledger_entry_balance_nonnegative"),
        ]

    def save(self, *args, **kwargs):
        if self.pk and type(self).objects.filter(pk=self.pk).exists():
            raise ValidationError("Ledger entries are immutable.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Ledger entries cannot be deleted.")


class AuditEventQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ValidationError("Audit events are immutable.")

    def delete(self):
        raise ValidationError("Audit events cannot be deleted.")


class AuditEvent(models.Model):
    class EventType(models.TextChoices):
        ACCOUNT_REGISTERED = "account_registered", "Account registered"
        LOGIN_SUCCEEDED = "login_succeeded", "Login succeeded"
        LOGOUT_SUCCEEDED = "logout_succeeded", "Logout succeeded"
        TRANSFER_COMPLETED = "transfer_completed", "Transfer completed"

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="audit_events",
        null=True,
        blank=True,
    )
    transfer = models.ForeignKey(
        Transfer,
        on_delete=models.PROTECT,
        related_name="audit_events",
        null=True,
        blank=True,
    )
    event_type = models.CharField(max_length=32, choices=EventType.choices)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = AuditEventQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at", "-pk"]

    def save(self, *args, **kwargs):
        if self.pk and type(self).objects.filter(pk=self.pk).exists():
            raise ValidationError("Audit events are immutable.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Audit events cannot be deleted.")
