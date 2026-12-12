import json

from django.core.management.base import BaseCommand, CommandError
from django.db.models import Sum

from ledger.models import Account, LedgerEntry, Transfer


class Command(BaseCommand):
    help = "Check transfer ledger balancing and compare current account balances with their latest ledger entries."

    def add_arguments(self, parser):
        parser.add_argument(
            "--fail-on-issues",
            action="store_true",
            help="Exit with an error status when reconciliation finds integrity issues.",
        )

    def handle(self, *args, **options):
        issues = []
        warnings = []
        checked_transfers = 0
        checked_accounts = 0
        accounts_without_entries = 0

        for transfer in Transfer.objects.prefetch_related("entries").iterator():
            checked_transfers += 1
            entries = list(transfer.entries.all())
            debits = [entry for entry in entries if entry.direction == LedgerEntry.Direction.DEBIT]
            credits = [entry for entry in entries if entry.direction == LedgerEntry.Direction.CREDIT]

            valid = (
                len(entries) == 2
                and len(debits) == 1
                and len(credits) == 1
                and debits[0].account_id == transfer.sender_id
                and credits[0].account_id == transfer.recipient_id
                and debits[0].amount == transfer.amount
                and credits[0].amount == transfer.amount
            )
            if not valid:
                issues.append({
                    "type": "transfer_ledger_mismatch",
                    "transfer_reference": transfer.reference,
                    "entry_count": len(entries),
                })

        totals = LedgerEntry.objects.aggregate(
            debits=Sum("amount", filter=None)  # Replaced below with explicit direction queries.
        )
        debit_total = LedgerEntry.objects.filter(
            direction=LedgerEntry.Direction.DEBIT
        ).aggregate(total=Sum("amount"))["total"] or 0
        credit_total = LedgerEntry.objects.filter(
            direction=LedgerEntry.Direction.CREDIT
        ).aggregate(total=Sum("amount"))["total"] or 0
        if debit_total != credit_total:
            issues.append({
                "type": "global_ledger_imbalance",
                "debit_total": str(debit_total),
                "credit_total": str(credit_total),
            })

        for account in Account.objects.iterator():
            checked_accounts += 1
            latest = LedgerEntry.objects.filter(account_id=account.pk).order_by("-created_at", "-pk").first()
            if latest is None:
                accounts_without_entries += 1
                if account.balance != 0:
                    warnings.append({
                        "type": "untracked_opening_balance",
                        "account_number": account.account_number,
                        "balance": str(account.balance),
                    })
                continue
            if latest.balance_after != account.balance:
                issues.append({
                    "type": "account_balance_mismatch",
                    "account_number": account.account_number,
                    "account_balance": str(account.balance),
                    "latest_ledger_balance": str(latest.balance_after),
                })

        report = {
            "status": "failed" if issues else "ok",
            "checked_transfers": checked_transfers,
            "checked_accounts": checked_accounts,
            "accounts_without_ledger_entries": accounts_without_entries,
            "debit_total": str(debit_total),
            "credit_total": str(credit_total),
            "issues": issues,
            "warnings": warnings,
        }
        self.stdout.write(json.dumps(report, indent=2, sort_keys=True))
        if issues and options["fail_on_issues"]:
            raise CommandError("Ledger reconciliation found integrity issues.")
