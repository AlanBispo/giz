from django.urls import path

from .views import PainelDaCoordenacaoView

urlpatterns = [
    path("", PainelDaCoordenacaoView.as_view(), name="painel-da-coordenacao"),
]
