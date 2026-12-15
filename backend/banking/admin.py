from django.contrib import admin

from .models import Account, BatchRun, Customer, Transaction


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ["full_name", "user"]
    search_fields = ["full_name", "user__username"]


@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    list_display = ["acct_id", "customer", "balance", "opened_at"]
    search_fields = ["acct_id", "customer__full_name"]
    # Balances change only through the COBOL batch.
    readonly_fields = ["balance"]


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ["id", "account", "type", "amount", "status", "reason", "created_at"]
    list_filter = ["status", "type"]
    search_fields = ["account__acct_id"]
    readonly_fields = ["status", "reason", "batch_run", "created_by"]


@admin.register(BatchRun)
class BatchRunAdmin(admin.ModelAdmin):
    list_display = [
        "id",
        "status",
        "started_at",
        "transactions_read",
        "transactions_posted",
        "transactions_rejected",
    ]
    readonly_fields = [f.name for f in BatchRun._meta.fields]

    # Runs are created by POST /api/batch/run/, never by hand.
    def has_add_permission(self, request):
        return False
