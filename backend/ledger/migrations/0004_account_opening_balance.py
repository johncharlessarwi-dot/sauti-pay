from decimal import Decimal

from django.db import migrations, models
from django.db.models import Sum
from django.db.models import Q


def backfill_opening_balances(apps, schema_editor):
    Account = apps.get_model("ledger", "Account")
    LedgerEntry = apps.get_model("ledger", "LedgerEntry")
    database = schema_editor.connection.alias

    for account in Account.objects.using(database).all().iterator(chunk_size=200):
        debits = LedgerEntry.objects.using(database).filter(
            account_id=account.pk,
            direction="debit",
        ).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        credits = LedgerEntry.objects.using(database).filter(
            account_id=account.pk,
            direction="credit",
        ).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        opening_balance = account.balance + debits - credits
        if opening_balance < 0:
            raise RuntimeError(
                f"Cannot safely derive opening balance for account {account.account_number}."
            )
        Account.objects.using(database).filter(pk=account.pk).update(
            opening_balance=opening_balance
        )


class Migration(migrations.Migration):
    dependencies = [
        ("ledger", "0003_auditevent"),
    ]

    operations = [
        migrations.AddField(
            model_name="account",
            name="opening_balance",
            field=models.DecimalField(decimal_places=2, default=0, max_digits=14),
        ),
        migrations.RunPython(backfill_opening_balances, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="account",
            constraint=models.CheckConstraint(
                condition=Q(opening_balance__gte=0),
                name="ledger_account_opening_balance_nonnegative",
            ),
        ),
    ]
