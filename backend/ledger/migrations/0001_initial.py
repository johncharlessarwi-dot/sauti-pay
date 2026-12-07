import uuid

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(
            name="Account",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("account_number", models.CharField(max_length=24, unique=True)),
                ("balance", models.DecimalField(decimal_places=2, default=0, max_digits=14)),
                ("currency", models.CharField(default="TZS", max_length=3)),
                ("status", models.CharField(choices=[("active", "Active"), ("frozen", "Frozen"), ("closed", "Closed")], default="active", max_length=12)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("owner", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="wallet", to=settings.AUTH_USER_MODEL)),
            ],
            options={"constraints": [
                models.CheckConstraint(condition=models.Q(("balance__gte", 0)), name="ledger_account_balance_nonnegative"),
                models.CheckConstraint(condition=models.Q(("currency", "TZS")), name="ledger_account_currency_tzs"),
            ]},
        ),
        migrations.CreateModel(
            name="Transfer",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("amount", models.DecimalField(decimal_places=2, max_digits=12)),
                ("currency", models.CharField(default="TZS", max_length=3)),
                ("idempotency_key", models.CharField(max_length=80, unique=True)),
                ("reference", models.CharField(max_length=32, unique=True)),
                ("narration", models.CharField(blank=True, max_length=140)),
                ("status", models.CharField(choices=[("completed", "Completed"), ("reversed", "Reversed")], default="completed", max_length=12)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("recipient", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="received_transfers", to="ledger.account")),
                ("sender", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="sent_transfers", to="ledger.account")),
            ],
            options={"ordering": ["-created_at"], "constraints": [
                models.CheckConstraint(condition=models.Q(("amount__gt", 0)), name="ledger_transfer_amount_positive"),
                models.CheckConstraint(condition=~models.Q(("sender", models.F("recipient"))), name="ledger_transfer_distinct_accounts"),
                models.CheckConstraint(condition=models.Q(("currency", "TZS")), name="ledger_transfer_currency_tzs"),
            ]},
        ),
    ]
