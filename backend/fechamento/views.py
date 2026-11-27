from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.exceptions import NotFound
from rest_framework.exceptions import ValidationError as ErroEntrada
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from atividades.permissions import Aluno, Professor
from contas.models import Usuario
from escolas.models import Escola, Turma, VinculoDocente
from escolas.permissions import CoordenaEscola, DirigeEscola

from . import services
from .serializers import ApuracaoSerializer, RecuperacaoSerializer

SEM_ESCOLA = "Cadastre a escola no admin do Django."


def _responder(itens: list[services.Apuracao]) -> Response:
    return Response(ApuracaoSerializer(itens, many=True).data)


@method_decorator(never_cache, name="dispatch")
class ApuracaoDaTurmaView(APIView):
    permission_classes = [CoordenaEscola]

    def get(self, request: Request, pk: int) -> Response:
        turma = get_object_or_404(Turma.objects.select_related("ano_letivo"), pk=pk)
        try:
            return _responder(services.apuracao_da_turma(turma=turma))
        except Escola.DoesNotExist as erro:
            raise NotFound(SEM_ESCOLA) from erro


@method_decorator(never_cache, name="dispatch")
class FecharTurmaView(APIView):
    permission_classes = [DirigeEscola]

    def post(self, request: Request, pk: int) -> Response:
        turma = get_object_or_404(Turma.objects.select_related("ano_letivo"), pk=pk)
        try:
            return _responder(services.fechar_turma(diretoria=request.user, turma=turma))
        except Escola.DoesNotExist as erro:
            raise NotFound(SEM_ESCOLA) from erro


@method_decorator(never_cache, name="dispatch")
class RecuperacaoView(APIView):
    permission_classes = [Professor]

    def get(self, request: Request, pk: int) -> Response:
        try:
            vinculo = services.vinculo_do_professor(professor=request.user, vinculo_id=pk)
            return _responder(services.apuracao_da_turma(
                turma=vinculo.turma, disciplinas=[vinculo.disciplina], somente_atuais=True,
            ))
        except VinculoDocente.DoesNotExist as erro:
            raise NotFound() from erro
        except Escola.DoesNotExist as erro:
            raise NotFound(SEM_ESCOLA) from erro

    def post(self, request: Request, pk: int) -> Response:
        entrada = RecuperacaoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            item = services.registrar_recuperacao(
                professor=request.user, vinculo_id=pk,
                aluno_id=entrada.validated_data["aluno"], nota=entrada.validated_data["nota"],
            )
        except ValidationError as erro:
            raise ErroEntrada(erro.message_dict) from erro
        except (VinculoDocente.DoesNotExist, Usuario.DoesNotExist) as erro:
            raise NotFound() from erro
        except Escola.DoesNotExist as erro:
            raise NotFound(SEM_ESCOLA) from erro
        return Response(ApuracaoSerializer(item).data)


@method_decorator(never_cache, name="dispatch")
class MeuResultadoView(APIView):
    permission_classes = [Aluno]

    def get(self, request: Request) -> Response:
        try:
            return _responder(services.apuracao_do_aluno(aluno=request.user))
        except Escola.DoesNotExist as erro:
            raise NotFound(SEM_ESCOLA) from erro
