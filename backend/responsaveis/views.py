from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import status
from rest_framework.exceptions import APIException, NotFound, ValidationError as ErroEntrada
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from contas.models import Usuario
from contas.services import criar_conta
from escolas.permissions import DirigeEscola

from . import selectors, serializers, services
from .acompanhamento import consultar_acompanhamento
from .models import VinculoResponsavel
from .permissions import Responsavel


@method_decorator(never_cache, name="dispatch")
class CadastroResponsavelView(APIView):
    permission_classes = [DirigeEscola]

    def post(self, request: Request) -> Response:
        entrada = serializers.ContaResponsavelSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            conta = criar_conta(perfil=Usuario.Perfil.RESPONSAVEL, **entrada.validated_data)
        except ValidationError as erro:
            raise ErroEntrada(erro.message_dict) from erro
        return Response(serializers.PessoaVinculoSerializer(conta).data, status=status.HTTP_201_CREATED)


@method_decorator(never_cache, name="dispatch")
class GestaoVinculosView(APIView):
    permission_classes = [DirigeEscola]

    def get(self, request: Request) -> Response:
        return Response({
            "alunos": serializers.AlunoParaVinculoSerializer(selectors.alunos_para_vinculo(), many=True).data,
            "responsaveis": serializers.PessoaVinculoSerializer(selectors.responsaveis_para_vinculo(), many=True).data,
            "vinculos": serializers.VinculoGestaoSerializer(selectors.vinculos_para_gestao(), many=True).data,
        })

    def post(self, request: Request) -> Response:
        entrada = serializers.NovoVinculoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            vinculo = services.habilitar_vinculo(diretoria=request.user, **entrada.validated_data)
        except ValidationError as erro:
            raise ErroEntrada(erro.message_dict) from erro
        except Usuario.DoesNotExist as erro:
            raise NotFound("Aluno ou responsável indisponível.") from erro
        return Response(serializers.VinculoGestaoSerializer(vinculo).data, status=status.HTTP_201_CREATED)


class ConflitoRestricao(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "A restrição mudou. Feche o formulário e reabra o vínculo antes de salvar."
    default_code = "restricao_desatualizada"


@method_decorator(never_cache, name="dispatch")
class AtualizacaoVinculoView(APIView):
    permission_classes = [DirigeEscola]

    def patch(self, request: Request, pk: int) -> Response:
        entrada = serializers.AtualizacaoVinculoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            vinculo = services.atualizar_vinculo(diretoria=request.user, vinculo_id=pk, **entrada.validated_data)
        except ValidationError as erro:
            raise ErroEntrada(erro.message_dict) from erro
        except services.RestricaoDesatualizada as erro:
            raise ConflitoRestricao() from erro
        except VinculoResponsavel.DoesNotExist as erro:
            raise NotFound() from erro
        return Response(serializers.VinculoGestaoSerializer(vinculo).data)


@method_decorator(never_cache, name="dispatch")
class AlunosAcompanhadosView(APIView):
    permission_classes = [Responsavel]

    def get(self, request: Request) -> Response:
        vinculos = selectors.vinculos_vigentes(responsavel=request.user).select_related("aluno")
        return Response(serializers.AlunoAcompanhadoSerializer(vinculos, many=True).data)


@method_decorator(never_cache, name="dispatch")
class AcompanhamentoView(APIView):
    permission_classes = [Responsavel]

    def get(self, request: Request, pk: int) -> Response:
        vinculo = get_object_or_404(
            selectors.vinculos_vigentes(responsavel=request.user).select_related("aluno"), aluno_id=pk,
        )
        return Response(consultar_acompanhamento(vinculo=vinculo))
