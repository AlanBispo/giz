from django.urls import path

from .views import AtaDeResultadosView, FichaIndividualView, HistoricoEscolarView

urlpatterns = [
    path("alunos/<int:aluno_id>/ficha/<int:ano>/", FichaIndividualView.as_view(), name="ficha-individual"),
    path("alunos/<int:aluno_id>/historico/", HistoricoEscolarView.as_view(), name="historico-escolar"),
    path("turmas/<int:pk>/ata/", AtaDeResultadosView.as_view(), name="ata-de-resultados"),
]
