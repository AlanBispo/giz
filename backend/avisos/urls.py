from rest_framework.routers import SimpleRouter

from .views import AvisoViewSet

router = SimpleRouter(use_regex_path=False)
router.register("", AvisoViewSet, basename="aviso")
urlpatterns = router.urls
