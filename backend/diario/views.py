from django.core.exceptions import ValidationError
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.exceptions import NotFound, ValidationError as ErroEntrada
from rest_framework.pagination import PageNumberPagination
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from atividades.permissions import Professor
from calendario.models import ItemCalendario
from escolas.permissions import CoordenaEscola

from .selectors import aulas_do_diario, filtrar_aulas, opcoes_do_diario
from .serializers import AulaDiarioSerializer, ConteudoSerializer, FiltrosDiarioSerializer
from .services import registrar_conteudo


@method_decorator(never_cache, name="dispatch")
class DiarioView(APIView):
    permission_classes = [Professor | CoordenaEscola]

    def get(self, request: Request) -> Response:
        filtros = FiltrosDiarioSerializer(data=request.query_params)
        filtros.is_valid(raise_exception=True)
        aulas = aulas_do_diario(usuario=request.user)
        pagina = PageNumberPagination()
        pagina.page_size = 50
        itens = pagina.paginate_queryset(filtrar_aulas(aulas=aulas, **filtros.validated_data), request)
        resposta = pagina.get_paginated_response(AulaDiarioSerializer(itens, many=True).data)
        resposta.data["opcoes"] = opcoes_do_diario(aulas=aulas)
        return resposta


@method_decorator(never_cache, name="dispatch")
class ConteudoView(APIView):
    permission_classes = [Professor]

    def patch(self, request: Request, pk: int) -> Response:
        entrada = ConteudoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            registrar_conteudo(professor=request.user, aula_id=pk, **entrada.validated_data)
        except ValidationError as erro:
            raise ErroEntrada(erro.message_dict) from erro
        except ItemCalendario.DoesNotExist as erro:
            raise NotFound("Aula do diário não encontrada.") from erro
        return Response(AulaDiarioSerializer(aulas_do_diario(usuario=request.user).get(pk=pk)).data)
