from rest_framework.routers import DefaultRouter

from .views import CodeQualityProjectInfoViewSet, RuleBaseViewSet, SummaryGroupViewSet

router = DefaultRouter()
router.register("summary-groups", SummaryGroupViewSet, basename="cq-summary-group")
router.register("projects", CodeQualityProjectInfoViewSet, basename="cq-project")
router.register("rules", RuleBaseViewSet, basename="cq-rule")

urlpatterns = router.urls
