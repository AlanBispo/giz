from django.core.exceptions import ValidationError
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.exceptions import NotFound
from rest_framework.exceptions import ValidationError as ErroEntrada
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from atividades.models import Publicacao
from atividades.permissions import Aluno, Professor
from notas.services import LancamentoDesatualizado
from notas.views import ConflitoLancamento

from . import services
from .models import EnvioProva, ProvaOnline
from .selectors import prova_para_o_aluno, prova_para_o_professor, provas_visiveis
from .serializers import (
    CorrecaoSerializer, EnvioInformadoSerializer, MeuEnvioSerializer, ProvaDoAlunoSerializer,
    ProvaDoProfessorSerializer, ProvaInformadaSerializer,
)


def _publicacao(request: Request, pk: int) -> Publicacao:
    try:
        return provas_visiveis(usuario=request.user).get(pk=pk)
    except Publicacao.DoesNotExist as erro:
        raise NotFound() from erro


def _visao_do_professor(request: Request, pk: int) -> Response:
    dados = prova_para_o_professor(publicacao=_publicacao(request, pk))
    return Response(ProvaDoProfessorSerializer(dados).data)


@method_decorator(never_cache, name="dispatch")
class ProvaView(APIView):
    permission_classes = [Professor]

    def get(self, request: Request, pk: int) -> Response:
        return _visao_do_professor(request, pk)

    def post(self, request: Request, pk: int) -> Response:
        entrada = ProvaInformadaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            services.salvar_prova(professor=request.user, publicacao_id=pk, **entrada.validated_data)
        except ValidationError as erro:
            raise ErroEntrada(erro.message_dict) from erro
        except Publicacao.DoesNotExist as erro:
            raise NotFound() from erro
        return _visao_do_professor(request, pk)


@method_decorator(never_cache, name="dispatch")
class CorrecaoView(APIView):
    permission_classes = [Professor]

    def patch(self, request: Request, pk: int, envio: int) -> Response:
        entrada = CorrecaoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            services.corrigir_envio(
                professor=request.user, publicacao_id=pk, envio_id=envio, **entrada.validated_data,
            )
        except ValidationError as erro:
            raise ErroEntrada(erro.message_dict) from erro
        except LancamentoDesatualizado as erro:
            raise ConflitoLancamento() from erro
        except (Publicacao.DoesNotExist, EnvioProva.DoesNotExist) as erro:
            raise NotFound() from erro
        return _visao_do_professor(request, pk)


@method_decorator(never_cache, name="dispatch")
class MinhaProvaView(APIView):
    permission_classes = [Aluno]

    def get(self, request: Request, pk: int) -> Response:
        try:
            dados = prova_para_o_aluno(aluno=request.user, publicacao=_publicacao(request, pk))
        except ProvaOnline.DoesNotExist as erro:
            raise NotFound() from erro
        return Response(ProvaDoAlunoSerializer(dados).data)

    def post(self, request: Request, pk: int) -> Response:
        entrada = EnvioInformadoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            envio = services.enviar_prova(aluno=request.user, publicacao_id=pk, **entrada.validated_data)
        except ValidationError as erro:
            raise ErroEntrada(erro.message_dict) from erro
        except (Publicacao.DoesNotExist, ProvaOnline.DoesNotExist) as erro:
            raise NotFound() from erro
        return Response(MeuEnvioSerializer(envio).data)
