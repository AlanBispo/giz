from datetime import date

from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.exceptions import ValidationError as ErroEntrada
from rest_framework.parsers import JSONParser
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from atividades.permissions import Professor
from atividades.selectors import vinculos_do_professor
from contas.models import Usuario
from escolas.models import Turma, VinculoDocente
from escolas.permissions import CoordenaEscola
from escolas.serializers import VinculoDocenteSerializer

from . import selectors, serializers, services


class Aluno(BasePermission):
    def has_permission(self, request: Request, view: APIView) -> bool:
        return request.user.is_authenticated and request.user.perfil == Usuario.Perfil.ALUNO


class ConflitoChamada(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "A chamada foi alterada. Recarregue antes de salvar novamente."
    default_code = "chamada_desatualizada"


@method_decorator(never_cache, name="dispatch")
class VinculosView(APIView):
    permission_classes = [Professor]

    def get(self, request: Request) -> Response:
        vinculos = vinculos_do_professor(professor=request.user).select_related(
            "professor", "turma__ano_letivo", "disciplina",
        ).order_by("-turma__ano_letivo__ano", "turma__nome", "disciplina__nome", "pk")
        return Response(VinculoDocenteSerializer(vinculos, many=True).data)


@method_decorator(never_cache, name="dispatch")
class ChamadaView(APIView):
    permission_classes = [Professor]
    parser_classes = [JSONParser]

    def _contexto(self, request: Request, *, pk: int, dia: str) -> tuple[VinculoDocente, date]:
        vinculo = get_object_or_404(vinculos_do_professor(professor=request.user).select_related(
            "turma__ano_letivo", "disciplina",
        ), pk=pk)
        entrada = serializers.DataChamadaSerializer(data={"data": dia})
        entrada.is_valid(raise_exception=True)
        return vinculo, entrada.validated_data["data"]

    def get(self, request: Request, pk: int, dia: str) -> Response:
        vinculo, data = self._contexto(request, pk=pk, dia=dia)
        try:
            chamada = services.consultar_chamada(vinculo=vinculo, data=data)
        except ValidationError as erro:
            raise ErroEntrada(erro.message_dict) from erro
        return Response(serializers.ChamadaSerializer(chamada).data)

    def patch(self, request: Request, pk: int, dia: str) -> Response:
        vinculo, data = self._contexto(request, pk=pk, dia=dia)
        entrada = serializers.AlteracaoChamadaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            chamada = services.salvar_chamada(vinculo=vinculo, data=data, **entrada.validated_data)
        except ValidationError as erro:
            raise ErroEntrada(erro.message_dict) from erro
        except services.ChamadaDesatualizada as erro:
            raise ConflitoChamada() from erro
        return Response(serializers.ChamadaSerializer(chamada).data)


@method_decorator(never_cache, name="dispatch")
class MinhasFaltasView(APIView):
    permission_classes = [Aluno]

    def get(self, request: Request) -> Response:
        faltas = selectors.faltas_do_aluno(aluno=request.user)
        return Response(serializers.FaltaSerializer(faltas, many=True).data)


@method_decorator(never_cache, name="dispatch")
class FrequenciaTurmaView(APIView):
    permission_classes = [CoordenaEscola]

    def get(self, request: Request, pk: int) -> Response:
        turma = get_object_or_404(Turma, pk=pk)
        frequencia = selectors.frequencia_da_turma(turma=turma)
        return Response(serializers.FrequenciaTurmaSerializer(frequencia, many=True).data)
