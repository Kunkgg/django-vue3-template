from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    AlertOverviewView,
    GroupViewSet,
    ProjectViewSet,
    SummaryIssuesView,
    WhiteListRuleViewSet,
)

router = DefaultRouter()
router.register("groups", GroupViewSet, basename="build-check-group")
router.register("projects", ProjectViewSet, basename="build-check-project")
router.register("whitelist-rules", WhiteListRuleViewSet, basename="build-check-whitelist-rule")

urlpatterns = [
    path("alerts/", AlertOverviewView.as_view(), name="build-check-alert-overview"),
    path(
        "summaries/<int:summary_id>/issues/",
        SummaryIssuesView.as_view(),
        name="build-check-summary-issues",
    ),
    *router.urls,
]
