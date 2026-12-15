from rest_framework import mixins, status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Account, BatchRun, Transaction
from .permissions import IsBankAdmin, IsTellerOrAdmin, is_admin, is_teller, role_of
from .serializers import AccountSerializer, BatchRunSerializer, TransactionSerializer
from .services.batch import BatchAlreadyRunning, run_end_of_day


class MeView(APIView):
    """GET /api/me/ - who is logged in and what they may do."""

    def get(self, request):
        user = request.user
        customer = getattr(user, "customer", None)
        return Response(
            {
                "username": user.username,
                "role": role_of(user),
                "full_name": customer.full_name if customer else user.get_full_name(),
            }
        )


class AccountViewSet(viewsets.ReadOnlyModelViewSet):
    """GET /api/accounts/ - customers see their own; staff see all."""

    serializer_class = AccountSerializer
    lookup_field = "acct_id"

    def get_queryset(self):
        user = self.request.user
        qs = Account.objects.select_related("customer")
        if is_admin(user) or is_teller(user):
            return qs
        return qs.filter(customer__user=user)


class TransactionViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    """
    GET  /api/transactions/?status=PENDING&account=ACC0000001
    POST /api/transactions/  {"account": "ACC0000001", "type": "D", "amount": "500.00"}

    New transactions are PENDING until the end-of-day batch posts them.
    """

    serializer_class = TransactionSerializer

    def get_permissions(self):
        if self.action == "create":
            return [IsTellerOrAdmin()]
        return super().get_permissions()

    def get_queryset(self):
        user = self.request.user
        qs = Transaction.objects.select_related("account", "created_by")
        if not (is_admin(user) or is_teller(user)):
            qs = qs.filter(account__customer__user=user)
        if status_filter := self.request.query_params.get("status"):
            qs = qs.filter(status=status_filter.upper())
        if account := self.request.query_params.get("account"):
            qs = qs.filter(account__acct_id=account)
        return qs

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class BatchRunViewSet(viewsets.ReadOnlyModelViewSet):
    """GET /api/batch/runs/ - history of end-of-day runs (admin only)."""

    serializer_class = BatchRunSerializer
    permission_classes = [IsBankAdmin]
    queryset = BatchRun.objects.select_related("started_by")


class RunBatchView(APIView):
    """POST /api/batch/run/ - run the COBOL end-of-day batch now (admin only)."""

    permission_classes = [IsBankAdmin]

    def post(self, request):
        try:
            run = run_end_of_day(user=request.user)
        except BatchAlreadyRunning as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_409_CONFLICT)
        code = status.HTTP_200_OK if run.status == BatchRun.Status.SUCCESS else status.HTTP_500_INTERNAL_SERVER_ERROR
        return Response(BatchRunSerializer(run).data, status=code)
