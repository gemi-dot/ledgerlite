"""
Fixed-width record formats shared with the COBOL programs.

Each function here matches one COBOL copybook exactly. If you change a
copybook, change the matching function too, or the two sides will read
each other's data wrongly.
"""

import unicodedata
from decimal import Decimal

ACCOUNT_RECORD_LEN = 52  # copybooks/ACCTREC.cpy
TRANSACTION_RECORD_LEN = 30  # copybooks/TXNREC.cpy
STATUS_RECORD_LEN = 48  # copybooks/STATREC.cpy

MAX_BALANCE_CENTS = 99_999_999_999  # PIC S9(9)V99
MAX_AMOUNT_CENTS = 999_999_999  # PIC 9(7)V99


class RecordError(ValueError):
    """A record could not be written or read in the agreed layout."""


def to_ascii(text: str, width: int) -> str:
    """Pad or cut text to an exact width, using plain ASCII only.

    COBOL counts bytes, not characters, so a name like "Peña" must become
    "Pena" or every field after it would shift by one position.
    """
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return plain[:width].ljust(width)


def to_cents(amount: Decimal) -> int:
    """Turn 1234.50 into 123450: COBOL's V99 means an implied decimal point."""
    return int((amount * 100).to_integral_value())


# ---------------------------------------------------------------------
# ACCTREC: ID X(10), NAME X(30), BALANCE S9(9)V99 SIGN LEADING SEPARATE
# ---------------------------------------------------------------------
def format_account_record(acct_id: str, name: str, balance: Decimal) -> str:
    cents = to_cents(balance)
    if abs(cents) > MAX_BALANCE_CENTS:
        raise RecordError(f"Balance {balance} of {acct_id} does not fit PIC S9(9)V99")
    sign = "-" if cents < 0 else "+"
    record = f"{to_ascii(acct_id, 10)}{to_ascii(name, 30)}{sign}{abs(cents):011d}"
    assert len(record) == ACCOUNT_RECORD_LEN
    return record


def parse_account_record(line: str) -> tuple[str, Decimal]:
    """Return (acct_id, balance) from one line of the account file."""
    line = line.rstrip("\r\n")
    if len(line) != ACCOUNT_RECORD_LEN:
        raise RecordError(f"Account record should be {ACCOUNT_RECORD_LEN} chars: {line!r}")
    acct_id = line[0:10].strip()
    sign, digits = line[40], line[41:52]
    if sign not in "+-" or not digits.isdigit():
        raise RecordError(f"Bad balance field in account record: {line!r}")
    balance = Decimal(int(digits)) / 100
    return acct_id, -balance if sign == "-" else balance


# ---------------------------------------------------------------------
# TXNREC: REF X(10), ACCT-ID X(10), TYPE X(1), AMOUNT 9(7)V99
# ---------------------------------------------------------------------
def format_transaction_record(ref: int, acct_id: str, txn_type: str, amount: Decimal) -> str:
    cents = to_cents(amount)
    if not 0 <= cents <= MAX_AMOUNT_CENTS:
        raise RecordError(f"Amount {amount} does not fit PIC 9(7)V99")
    record = f"{ref:010d}{to_ascii(acct_id, 10)}{to_ascii(txn_type, 1)}{cents:09d}"
    assert len(record) == TRANSACTION_RECORD_LEN
    return record


# ---------------------------------------------------------------------
# STATREC: REF X(10), STATUS X(8), REASON X(30)
# Line sequential files drop trailing spaces, so POSTED lines are short.
# ---------------------------------------------------------------------
def parse_status_record(line: str) -> tuple[int, str, str]:
    """Return (transaction id, POSTED or REJECTED, reason)."""
    line = line.rstrip("\r\n").ljust(STATUS_RECORD_LEN)
    ref, status, reason = line[0:10], line[10:18].strip(), line[18:48].strip()
    if not ref.isdigit() or status not in ("POSTED", "REJECTED"):
        raise RecordError(f"Bad status record: {line!r}")
    return int(ref), status, reason
