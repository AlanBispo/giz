from django.urls import path

from .views import IndicadoresDaTurmaView

urlpatterns = [
    path("turmas/<int:pk>/", IndicadoresDaTurmaView.as_view(), name="indicadores-da-turma"),
]
