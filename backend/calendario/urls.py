from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("", views.ItemCalendarioViewSet, basename="calendario")

urlpatterns = [
    path("opcoes/", views.OpcoesCalendarioView.as_view(), name="calendario-opcoes"),
    path("<int:pk>/cancelamento/", views.CancelamentoView.as_view(), name="calendario-cancelamento"),
    *router.urls,
]
