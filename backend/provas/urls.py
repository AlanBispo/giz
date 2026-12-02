from django.urls import path

from .views import CorrecaoView, MinhaProvaView, ProvaView

urlpatterns = [
    path("<int:pk>/", ProvaView.as_view(), name="prova-online"),
    path("<int:pk>/envios/<int:envio>/", CorrecaoView.as_view(), name="prova-correcao"),
    path("<int:pk>/minha/", MinhaProvaView.as_view(), name="prova-minha"),
]
