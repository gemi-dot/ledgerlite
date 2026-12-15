from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("accounts", views.AccountViewSet, basename="account")
router.register("transactions", views.TransactionViewSet, basename="transaction")
router.register("batch/runs", views.BatchRunViewSet, basename="batchrun")

urlpatterns = [
    path("me/", views.MeView.as_view(), name="me"),
    path("batch/run/", views.RunBatchView.as_view(), name="batch-run"),
    path("", include(router.urls)),
]
