from django.urls import path

from . import views

urlpatterns = [
    path("", views.DiarioView.as_view(), name="diario-list"),
    path("<int:pk>/", views.ConteudoView.as_view(), name="diario-conteudo"),
]
