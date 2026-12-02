from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.exceptions import NotFound
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from escolas.models import Escola, data_local_da_publicacao
from escolas.permissions import CoordenaEscola

from .selectors import painel
from .serializers import FiltroSerializer, PainelSerializer


@method_decorator(never_cache, name="dispatch")
class PainelDaCoordenacaoView(APIView):
    permission_classes = [CoordenaEscola]

    def get(self, request: Request) -> Response:
        filtro = FiltroSerializer(data=request.query_params)
        filtro.is_valid(raise_exception=True)
        try:
            dados = painel(hoje=data_local_da_publicacao(), filtros=filtro.validated_data)
        except Escola.DoesNotExist as erro:
            raise NotFound("Cadastre a escola no admin do Django.") from erro
        return Response(PainelSerializer(dados).data)
