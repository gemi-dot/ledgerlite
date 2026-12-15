"""
python manage.py test

The batch tests compile and run the real COBOL program, so GnuCOBOL must
be installed. They are skipped if cobc can't be found.
"""

import shutil
import tempfile
from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import Group, User
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from .models import Account, BatchRun, Customer, Transaction
from .permissions import TELLER_GROUP
from .services import records

HAS_COBC = shutil.which(settings.COBC) is not None


class RecordFormatTests(TestCase):
    """The Python side must write exactly what the COBOL copybooks expect."""

    def test_account_record_round_trip(self):
        line = records.format_account_record("ACC0000001", "Juan Dela Cruz", Decimal("15000.00"))
        self.assertEqual(line, "ACC0000001Juan Dela Cruz                +00001500000")
        self.assertEqual(records.parse_account_record(line), ("ACC0000001", Decimal("15000.00")))

    def test_negative_balance(self):
        line = records.format_account_record("ACC9", "X", Decimal("-12.34"))
        self.assertEqual(line[40:], "-00000001234")
        self.assertEqual(records.parse_account_record(line)[1], Decimal("-12.34"))

    def test_non_ascii_name_keeps_record_length(self):
        line = records.format_account_record("ACC1", "José Peña", Decimal("1"))
        self.assertEqual(len(line), records.ACCOUNT_RECORD_LEN)
        self.assertIn("Jose Pena", line)

    def test_transaction_record(self):
        line = records.format_transaction_record(42, "ACC0000001", "D", Decimal("5000.00"))
        self.assertEqual(line, "0000000042ACC0000001D000500000")

    def test_amount_too_large(self):
        with self.assertRaises(records.RecordError):
            records.format_transaction_record(1, "ACC1", "D", Decimal("10000000.00"))

    def test_status_record(self):
        self.assertEqual(records.parse_status_record("0000000007POSTED\n"), (7, "POSTED", ""))
        self.assertEqual(
            records.parse_status_record("0000000008REJECTEDINSUFFICIENT FUNDS"),
            (8, "REJECTED", "INSUFFICIENT FUNDS"),
        )


class LedgerTestCase(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user("admin", password="pw", is_staff=True)
        self.teller = User.objects.create_user("teller", password="pw")
        self.teller.groups.add(Group.objects.create(name=TELLER_GROUP))
        self.juan = User.objects.create_user("juan", password="pw")
        self.maria = User.objects.create_user("maria", password="pw")
        self.acct1 = Account.objects.create(
            acct_id="ACC0000001",
            customer=Customer.objects.create(user=self.juan, full_name="Juan Dela Cruz"),
            balance=Decimal("15000.00"),
        )
        self.acct2 = Account.objects.create(
            acct_id="ACC0000002",
            customer=Customer.objects.create(user=self.maria, full_name="Maria Santos"),
            balance=Decimal("250.50"),
        )
        self.client = APIClient()

    def as_user(self, user):
        self.client.force_authenticate(user)
        return self.client


class PermissionTests(LedgerTestCase):
    def test_customer_sees_only_own_accounts(self):
        data = self.as_user(self.juan).get("/api/accounts/").json()
        self.assertEqual([a["acct_id"] for a in data], ["ACC0000001"])

    def test_teller_sees_all_accounts(self):
        data = self.as_user(self.teller).get("/api/accounts/").json()
        self.assertEqual(len(data), 2)

    def test_customer_cannot_create_transaction(self):
        r = self.as_user(self.juan).post(
            "/api/transactions/", {"account": "ACC0000001", "type": "D", "amount": "10.00"}
        )
        self.assertEqual(r.status_code, 403)

    def test_teller_creates_pending_transaction(self):
        r = self.as_user(self.teller).post(
            "/api/transactions/", {"account": "ACC0000001", "type": "D", "amount": "10.00"}
        )
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["status"], "PENDING")
        # The balance does not change until the batch runs.
        self.acct1.refresh_from_db()
        self.assertEqual(self.acct1.balance, Decimal("15000.00"))

    def test_client_cannot_set_status(self):
        r = self.as_user(self.teller).post(
            "/api/transactions/",
            {"account": "ACC0000001", "type": "D", "amount": "10.00", "status": "POSTED"},
        )
        self.assertEqual(r.json()["status"], "PENDING")

    def test_only_admin_runs_batch(self):
        self.assertEqual(self.as_user(self.teller).post("/api/batch/run/").status_code, 403)

    def test_login_returns_token(self):
        r = APIClient().post("/api/token/", {"username": "juan", "password": "pw"})
        self.assertIn("access", r.json())


class BatchTests(LedgerTestCase):
    """End to end: Django -> files -> real GnuCOBOL program -> Django."""

    def setUp(self):
        super().setUp()
        if not HAS_COBC:
            self.skipTest("GnuCOBOL (cobc) is not installed")
        self.runs_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.runs_dir)
        override = override_settings(COBOL_RUNS_DIR=self.runs_dir)
        override.enable()
        self.addCleanup(override.disable)

    def add(self, account, txn_type, amount):
        return Transaction.objects.create(account=account, type=txn_type, amount=Decimal(amount))

    def test_end_of_day_posts_and_rejects(self):
        deposit = self.add(self.acct1, "D", "5000.00")
        overdraw = self.add(self.acct2, "W", "1000.00")
        small = self.add(self.acct2, "D", "49.50")

        r = self.as_user(self.admin).post("/api/batch/run/")
        self.assertEqual(r.status_code, 200, r.json())
        run = r.json()
        self.assertEqual(run["status"], "SUCCESS")
        self.assertEqual(
            (run["transactions_read"], run["transactions_posted"], run["transactions_rejected"]),
            (3, 2, 1),
        )
        self.assertIn("END OF DAY POSTING REPORT", run["report"])

        self.acct1.refresh_from_db()
        self.acct2.refresh_from_db()
        self.assertEqual(self.acct1.balance, Decimal("20000.00"))
        self.assertEqual(self.acct2.balance, Decimal("300.00"))

        for txn in (deposit, overdraw, small):
            txn.refresh_from_db()
        self.assertEqual(deposit.status, "POSTED")
        self.assertEqual(small.status, "POSTED")
        self.assertEqual(overdraw.status, "REJECTED")
        self.assertEqual(overdraw.reason, "INSUFFICIENT FUNDS")
        self.assertEqual(overdraw.batch_run_id, run["id"])

    def test_second_run_has_nothing_to_post(self):
        self.add(self.acct1, "D", "1.00")
        self.as_user(self.admin).post("/api/batch/run/")
        run = self.as_user(self.admin).post("/api/batch/run/").json()
        self.assertEqual(run["status"], "SUCCESS")
        self.assertEqual(run["transactions_read"], 0)
        self.acct1.refresh_from_db()
        self.assertEqual(self.acct1.balance, Decimal("15001.00"))

    def test_failure_changes_nothing(self):
        self.add(self.acct1, "D", "5000.00")
        with override_settings(COBC="no-such-compiler", COBOL_DIR=self._broken_cobol_dir()):
            r = self.as_user(self.admin).post("/api/batch/run/")
        self.assertEqual(r.status_code, 500)
        self.assertEqual(r.json()["status"], "FAILED")
        self.acct1.refresh_from_db()
        self.assertEqual(self.acct1.balance, Decimal("15000.00"))
        self.assertEqual(Transaction.objects.get().status, "PENDING")

    def test_cannot_start_while_running(self):
        BatchRun.objects.create(status=BatchRun.Status.RUNNING)
        self.assertEqual(self.as_user(self.admin).post("/api/batch/run/").status_code, 409)

    def _broken_cobol_dir(self):
        """A copy of the COBOL folder with no compiled program, so it must compile."""
        target = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, target)
        for sub in ("src", "copybooks"):
            shutil.copytree(settings.COBOL_DIR / sub, f"{target}/{sub}")
        from pathlib import Path

        return Path(target)
