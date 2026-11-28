from django.urls import path

from .views import ContextoView, EntregaView, PublicacaoDetalheView, PublicacoesView, SaldoView

urlpatterns = [
    path("contexto/", ContextoView.as_view(), name="contexto-atividades"),
    path("saldo/", SaldoView.as_view(), name="saldo-atividades"),
    path("", PublicacoesView.as_view(), name="publicacao-list"),
    path("<int:pk>/", PublicacaoDetalheView.as_view(), name="publicacao-detail"),
    path("<int:pk>/entrega/", EntregaView.as_view(), name="publicacao-entrega"),
]
