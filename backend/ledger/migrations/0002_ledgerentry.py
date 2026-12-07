from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("ledger", "0001_initial")]

    operations = [
        migrations.CreateModel(
            name="LedgerEntry",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("direction", models.CharField(choices=[("debit", "Debit"), ("credit", "Credit")], max_length=6)),
                ("amount", models.DecimalField(decimal_places=2, max_digits=12)),
                ("balance_after", models.DecimalField(decimal_places=2, max_digits=14)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("account", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="ledger_entries", to="ledger.account")),
                ("transfer", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="entries", to="ledger.transfer")),
            ],
            options={"ordering": ["created_at", "pk"], "constraints": [
                models.UniqueConstraint(fields=("transfer", "account"), name="ledger_entry_transfer_account_unique"),
                models.CheckConstraint(condition=models.Q(("amount__gt", 0)), name="ledger_entry_amount_positive"),
                models.CheckConstraint(condition=models.Q(("balance_after__gte", 0)), name="ledger_entry_balance_nonnegative"),
            ]},
        ),
    ]
