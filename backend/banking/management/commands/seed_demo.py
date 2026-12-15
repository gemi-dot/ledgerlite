"""
python manage.py seed_demo

Creates demo users, accounts and pending transactions so the whole
system can be tried right away. Safe to run more than once.

    admin  / admin12345   (admin: runs the batch)
    teller / teller12345  (teller: enters transactions)
    juan   / juan12345    (customer)
    maria  / maria12345   (customer)
    jose   / jose12345    (customer)
"""

from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand

from banking.models import Account, Customer, Transaction
from banking.permissions import TELLER_GROUP

CUSTOMERS = [
    # username, full name, account ID, opening balance
    ("juan", "Juan Dela Cruz", "ACC0000001", Decimal("15000.00")),
    ("maria", "Maria Santos", "ACC0000002", Decimal("250.50")),
    ("jose", "Jose Rizal", "ACC0000003", Decimal("100000.00")),
]

PENDING = [
    # account, type, amount. Two will post and two will be rejected.
    ("ACC0000001", "D", Decimal("5000.00")),  # posts
    ("ACC0000002", "W", Decimal("1000.00")),  # rejected: insufficient funds
    ("ACC0000003", "W", Decimal("2500.00")),  # posts
    ("ACC0000002", "D", Decimal("750.00")),  # posts
]


class Command(BaseCommand):
    help = "Create demo users, accounts and pending transactions."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete all transactions and batch runs, and restore opening balances.",
        )

    def handle(self, *args, reset=False, **options):
        teller_group, _ = Group.objects.get_or_create(name=TELLER_GROUP)

        admin = self._user("admin", "admin12345", is_staff=True, is_superuser=True)
        teller = self._user("teller", "teller12345")
        teller.groups.add(teller_group)

        if reset:
            from banking.models import BatchRun

            Transaction.objects.all().delete()
            BatchRun.objects.all().delete()
            self.stdout.write("Cleared transactions and batch runs.")

        for username, full_name, acct_id, opening in CUSTOMERS:
            user = self._user(username, f"{username}12345")
            customer, _ = Customer.objects.get_or_create(user=user, defaults={"full_name": full_name})
            account, created = Account.objects.get_or_create(
                acct_id=acct_id, defaults={"customer": customer, "balance": opening}
            )
            if reset and not created:
                account.balance = opening
                account.save(update_fields=["balance"])

        if not Transaction.objects.filter(status=Transaction.Status.PENDING).exists():
            for acct_id, txn_type, amount in PENDING:
                Transaction.objects.create(
                    account=Account.objects.get(acct_id=acct_id),
                    type=txn_type,
                    amount=amount,
                    created_by=teller,
                )
            self.stdout.write(f"Added {len(PENDING)} pending transactions.")

        self.stdout.write(self.style.SUCCESS("Demo data ready. Logins: admin, teller, juan, maria, jose"))

    def _user(self, username, password, **flags):
        user, created = User.objects.get_or_create(username=username, defaults=flags)
        if created:
            user.set_password(password)
            user.save()
        return user
