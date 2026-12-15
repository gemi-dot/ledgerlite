"""
LedgerLite data model.

The Account fields mirror the COBOL account record (copybooks/ACCTREC.cpy)
and the Transaction fields mirror the transaction record
(copybooks/TXNREC.cpy), so Django and COBOL agree on sizes:

    acct_id      PIC X(10)                         -> max_length=10
    name         PIC X(30)                         -> max_length=30
    balance      PIC S9(9)V99                      -> max_digits=11, 2 places
    amount       PIC 9(7)V99                       -> max_digits=9,  2 places
"""

from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models


class Customer(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="customer"
    )
    full_name = models.CharField(max_length=30)

    def __str__(self):
        return self.full_name


class Account(models.Model):
    acct_id = models.CharField(
        "account ID",
        max_length=10,
        unique=True,
        validators=[RegexValidator(r"^[A-Z0-9]{1,10}$", "Use up to 10 letters or digits.")],
    )
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="accounts")
    # Balances only change through the COBOL batch, never directly.
    balance = models.DecimalField(max_digits=11, decimal_places=2, default=Decimal("0.00"))
    opened_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["acct_id"]

    def __str__(self):
        return f"{self.acct_id} ({self.customer})"


class BatchRun(models.Model):
    class Status(models.TextChoices):
        RUNNING = "RUNNING", "Running"
        SUCCESS = "SUCCESS", "Success"
        FAILED = "FAILED", "Failed"

    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    started_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.RUNNING)
    transactions_read = models.PositiveIntegerField(default=0)
    transactions_posted = models.PositiveIntegerField(default=0)
    transactions_rejected = models.PositiveIntegerField(default=0)
    report = models.TextField(blank=True)  # output/report.txt from COBOL
    log = models.TextField(blank=True)  # what the program printed
    error = models.TextField(blank=True)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self):
        return f"Batch #{self.pk} {self.status}"


class Transaction(models.Model):
    class Type(models.TextChoices):
        DEPOSIT = "D", "Deposit"
        WITHDRAWAL = "W", "Withdrawal"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        POSTED = "POSTED", "Posted"
        REJECTED = "REJECTED", "Rejected"

    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="transactions")
    type = models.CharField(max_length=1, choices=Type.choices)
    amount = models.DecimalField(
        max_digits=9, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    reason = models.CharField(max_length=30, blank=True)  # rejection reason from COBOL
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    batch_run = models.ForeignKey(
        BatchRun, null=True, blank=True, on_delete=models.SET_NULL, related_name="transactions"
    )

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"#{self.pk} {self.get_type_display()} {self.amount} -> {self.account.acct_id}"
