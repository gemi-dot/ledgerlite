"""
End-of-day batch: the bridge between Django and GnuCOBOL.

    1. Export   accounts and pending transactions to fixed-width files
    2. Run      the compiled COBOL program POSTTXN on those files
    3. Import   new balances and each transaction's result back into the database

Each run gets its own folder, cobol/runs/run-<id>/, holding the exact
input and output files, so you can always see what COBOL received and
what it produced. The program finds its files through DD_ environment
variables, the same idea as DD statements in mainframe JCL.
"""

import os
import subprocess
from pathlib import Path

from django.conf import settings
from django.db import transaction as db_transaction
from django.utils import timezone

from banking.models import Account, BatchRun, Transaction

from . import records

PROGRAM = "POSTTXN"


class BatchError(Exception):
    """The batch could not finish. No balances were changed."""


class BatchAlreadyRunning(BatchError):
    pass


# ---------------------------------------------------------------------
# Compiling
# ---------------------------------------------------------------------
def program_path() -> Path:
    return Path(settings.COBOL_DIR) / "bin" / PROGRAM.lower()


def ensure_compiled() -> Path:
    """Compile POSTTXN with cobc if the program is missing or out of date."""
    cobol_dir = Path(settings.COBOL_DIR)
    source = cobol_dir / "src" / f"{PROGRAM}.cbl"
    copybooks = cobol_dir / "copybooks"
    binary = program_path()

    newest_source = max(
        [source.stat().st_mtime] + [c.stat().st_mtime for c in copybooks.glob("*.cpy")]
    )
    if binary.exists() and binary.stat().st_mtime >= newest_source:
        return binary

    binary.parent.mkdir(exist_ok=True)
    try:
        result = subprocess.run(
            [settings.COBC, "-x", "-I", str(copybooks), "-o", str(binary), str(source)],
            capture_output=True,
            text=True,
            timeout=settings.COBOL_TIMEOUT_SECONDS,
        )
    except FileNotFoundError:
        raise BatchError(
            f"GnuCOBOL compiler '{settings.COBC}' not found. Install GnuCOBOL, "
            "or set the COBC environment variable to the full path of cobc."
        )
    if result.returncode != 0:
        raise BatchError(f"COBOL compile failed:\n{result.stderr}")
    return binary


# ---------------------------------------------------------------------
# The batch
# ---------------------------------------------------------------------
def run_end_of_day(user=None) -> BatchRun:
    """Run the full batch and return the BatchRun record (SUCCESS or FAILED)."""
    if BatchRun.objects.filter(status=BatchRun.Status.RUNNING).exists():
        raise BatchAlreadyRunning("Another batch is already running.")

    run = BatchRun.objects.create(started_by=user)
    try:
        _run(run)
    except Exception as exc:  # record every failure on the run itself
        run.status = BatchRun.Status.FAILED
        run.error = str(exc)
        run.finished_at = timezone.now()
        run.save()
    return run


def _run(run: BatchRun) -> None:
    binary = ensure_compiled()

    work = Path(settings.COBOL_RUNS_DIR) / f"run-{run.pk:05d}"
    (work / "in").mkdir(parents=True, exist_ok=True)
    (work / "out").mkdir(exist_ok=True)
    dd = {
        "ACCTIN": work / "in" / "accounts.dat",
        "TXNIN": work / "in" / "transactions.dat",
        "ACCTOUT": work / "out" / "accounts-new.dat",
        "TXNSTAT": work / "out" / "txn-status.dat",
        "REJECTS": work / "out" / "rejects.dat",
        "REPORT": work / "out" / "report.txt",
    }

    # 1. Export ----------------------------------------------------------
    accounts = list(Account.objects.select_related("customer"))
    pending = list(
        Transaction.objects.filter(status=Transaction.Status.PENDING)
        .select_related("account")
        .order_by("id")
    )
    with open(dd["ACCTIN"], "w", encoding="ascii", newline="\n") as f:
        for a in accounts:
            f.write(records.format_account_record(a.acct_id, a.customer.full_name, a.balance) + "\n")
    with open(dd["TXNIN"], "w", encoding="ascii", newline="\n") as f:
        for t in pending:
            f.write(
                records.format_transaction_record(t.pk, t.account.acct_id, t.type, t.amount) + "\n"
            )

    # 2. Run COBOL -------------------------------------------------------
    env = os.environ.copy()
    env.update({f"DD_{name}": str(path) for name, path in dd.items()})
    result = subprocess.run(
        [str(binary)],
        cwd=work,
        env=env,
        capture_output=True,
        text=True,
        timeout=settings.COBOL_TIMEOUT_SECONDS,
    )
    run.log = (result.stdout + result.stderr).strip()
    if result.returncode != 0:
        raise BatchError(f"{PROGRAM} ended with return code {result.returncode}")
    for name in ("ACCTOUT", "TXNSTAT", "REPORT"):
        if not dd[name].exists():
            raise BatchError(f"{PROGRAM} did not write its {name} file")

    # 3. Read and check COBOL's output before touching the database ------
    with open(dd["ACCTOUT"], encoding="ascii") as f:
        new_balances = dict(records.parse_account_record(line) for line in f if line.strip())
    with open(dd["TXNSTAT"], encoding="ascii") as f:
        statuses = [records.parse_status_record(line) for line in f if line.strip()]

    exported_ids = {t.pk for t in pending}
    returned_ids = {ref for ref, _, _ in statuses}
    if returned_ids != exported_ids:
        raise BatchError(
            f"Status file does not match the export: sent {len(exported_ids)} "
            f"transactions, got results for {len(returned_ids)}"
        )
    if set(new_balances) != {a.acct_id for a in accounts}:
        raise BatchError("Account output file does not match the accounts that were sent")

    # 4. Import: all or nothing ------------------------------------------
    with db_transaction.atomic():
        for acct in accounts:
            if acct.balance != new_balances[acct.acct_id]:
                acct.balance = new_balances[acct.acct_id]
                acct.save(update_fields=["balance"])

        by_id = {t.pk: t for t in pending}
        for ref, status, reason in statuses:
            txn = by_id[ref]
            txn.status = status
            txn.reason = reason
            txn.batch_run = run
            txn.save(update_fields=["status", "reason", "batch_run"])

        run.transactions_read = len(statuses)
        run.transactions_posted = sum(1 for _, s, _ in statuses if s == "POSTED")
        run.transactions_rejected = run.transactions_read - run.transactions_posted
        run.report = dd["REPORT"].read_text(encoding="ascii")
        run.status = BatchRun.Status.SUCCESS
        run.finished_at = timezone.now()
        run.save()
