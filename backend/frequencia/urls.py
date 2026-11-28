from django.urls import path

from .views import ChamadaView, FrequenciaTurmaView, MinhasFaltasView, VinculosView

urlpatterns = [
    path("vinculos/", VinculosView.as_view(), name="frequencia-vinculos"),
    path("chamadas/<int:pk>/<str:dia>/", ChamadaView.as_view(), name="frequencia-chamada"),
    path("minhas-faltas/", MinhasFaltasView.as_view(), name="frequencia-minhas-faltas"),
    path("turmas/<int:pk>/", FrequenciaTurmaView.as_view(), name="frequencia-da-turma"),
]
