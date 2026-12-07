from rest_framework.routers import DefaultRouter

from .views import GroupViewSet, ProjectViewSet, WhiteListRuleViewSet

router = DefaultRouter()
router.register("groups", GroupViewSet, basename="build-check-group")
router.register("projects", ProjectViewSet, basename="build-check-project")
router.register("whitelist-rules", WhiteListRuleViewSet, basename="build-check-whitelist-rule")

urlpatterns = router.urls
