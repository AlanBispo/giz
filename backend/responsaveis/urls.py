from django.urls import path

from . import views

urlpatterns = [
    path("gestao/", views.GestaoVinculosView.as_view(), name="responsaveis-gestao"),
    path("gestao/contas/", views.CadastroResponsavelView.as_view(), name="responsaveis-contas"),
    path("gestao/<int:pk>/", views.AtualizacaoVinculoView.as_view(), name="responsaveis-vinculo"),
    path("alunos/", views.AlunosAcompanhadosView.as_view(), name="responsaveis-alunos"),
    path("alunos/<int:pk>/", views.AcompanhamentoView.as_view(), name="responsaveis-acompanhamento"),
]
