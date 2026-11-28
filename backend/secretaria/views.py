from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.exceptions import NotFound
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from contas.models import Usuario
from escolas.models import AnoLetivo, Escola, Matricula, Turma
from escolas.permissions import CoordenaEscola

from . import services
from .serializers import AtaSerializer, FichaIndividualSerializer, HistoricoSerializer, PeriodoDoHistoricoSerializer

SEM_ESCOLA = "Cadastre a escola no admin do Django."


def _aluno(pk: int) -> Usuario:
    return get_object_or_404(Usuario, pk=pk, perfil=Usuario.Perfil.ALUNO)


@method_decorator(never_cache, name="dispatch")
class FichaIndividualView(APIView):
    permission_classes = [CoordenaEscola]

    def get(self, request: Request, aluno_id: int, ano: int) -> Response:
        aluno = _aluno(aluno_id)
        ano_letivo = get_object_or_404(AnoLetivo, ano=ano)
        try:
            ficha = services.ficha_individual(aluno=aluno, ano_letivo=ano_letivo)
        except Matricula.DoesNotExist as erro:
            raise NotFound("O aluno não tem matrícula neste ano letivo.") from erro
        except Escola.DoesNotExist as erro:
            raise NotFound(SEM_ESCOLA) from erro
        return Response(FichaIndividualSerializer(ficha).data)


@method_decorator(never_cache, name="dispatch")
class AtaDeResultadosView(APIView):
    permission_classes = [CoordenaEscola]

    def get(self, request: Request, pk: int) -> Response:
        turma = get_object_or_404(Turma.objects.select_related("ano_letivo"), pk=pk)
        try:
            return Response(AtaSerializer(services.ata_de_resultados(turma=turma)).data)
        except Escola.DoesNotExist as erro:
            raise NotFound(SEM_ESCOLA) from erro


@method_decorator(never_cache, name="dispatch")
class HistoricoEscolarView(APIView):
    permission_classes = [CoordenaEscola]

    def get(self, request: Request, aluno_id: int) -> Response:
        aluno = _aluno(aluno_id)
        periodo = PeriodoDoHistoricoSerializer(data=request.query_params)
        periodo.is_valid(raise_exception=True)
        try:
            historico = services.historico_escolar(aluno=aluno, **periodo.validated_data)
        except Escola.DoesNotExist as erro:
            raise NotFound(SEM_ESCOLA) from erro
        return Response(HistoricoSerializer(historico).data)
