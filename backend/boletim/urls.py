from django.urls import path

from .views import AlunosDaTurmaView, BoletimDaTurmaView, BoletimIndividualDaGestaoView, MeuBoletimView

urlpatterns = [
    path("meu/", MeuBoletimView.as_view(), name="meu-boletim"),
    path("turmas/<int:pk>/", BoletimDaTurmaView.as_view(), name="boletim-da-turma"),
    path("turmas/<int:pk>/alunos/", AlunosDaTurmaView.as_view(), name="boletim-alunos-da-turma"),
    path(
        "turmas/<int:pk>/alunos/<int:aluno_id>/", BoletimIndividualDaGestaoView.as_view(),
        name="boletim-individual-da-gestao",
    ),
]
