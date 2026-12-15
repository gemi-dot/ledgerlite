from rest_framework import serializers

from .models import Account, BatchRun, Transaction


class AccountSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.full_name", read_only=True)

    class Meta:
        model = Account
        fields = ["acct_id", "customer_name", "balance", "opened_at"]


class TransactionSerializer(serializers.ModelSerializer):
    # Clients refer to accounts by their account ID, e.g. "ACC0000001".
    account = serializers.SlugRelatedField(slug_field="acct_id", queryset=Account.objects.all())
    type_display = serializers.CharField(source="get_type_display", read_only=True)
    created_by = serializers.CharField(source="created_by.username", read_only=True, default=None)

    class Meta:
        model = Transaction
        fields = [
            "id",
            "account",
            "type",
            "type_display",
            "amount",
            "status",
            "reason",
            "created_at",
            "created_by",
            "batch_run",
        ]
        # Only COBOL decides the outcome; clients can't set these.
        read_only_fields = ["status", "reason", "created_at", "batch_run"]


class BatchRunSerializer(serializers.ModelSerializer):
    started_by = serializers.CharField(source="started_by.username", read_only=True, default=None)

    class Meta:
        model = BatchRun
        fields = [
            "id",
            "status",
            "started_at",
            "finished_at",
            "started_by",
            "transactions_read",
            "transactions_posted",
            "transactions_rejected",
            "report",
            "log",
            "error",
        ]
        read_only_fields = fields
