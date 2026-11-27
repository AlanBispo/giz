from django.urls import path

from .views import ApuracaoDaTurmaView, FecharTurmaView, MeuResultadoView, RecuperacaoView

urlpatterns = [
    path("meu/", MeuResultadoView.as_view(), name="resultado-anual-meu"),
    path("turmas/<int:pk>/", ApuracaoDaTurmaView.as_view(), name="resultado-anual-da-turma"),
    path("turmas/<int:pk>/fechar/", FecharTurmaView.as_view(), name="resultado-anual-fechar"),
    path("recuperacao/<int:pk>/", RecuperacaoView.as_view(), name="resultado-anual-recuperacao"),
]
