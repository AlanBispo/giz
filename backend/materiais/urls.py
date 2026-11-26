from rest_framework.routers import SimpleRouter

from .views import MaterialViewSet

router = SimpleRouter(use_regex_path=False)
router.register("", MaterialViewSet, basename="material")
urlpatterns = router.urls
