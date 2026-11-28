from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import mixins, status, viewsets
from rest_framework.exceptions import NotFound, ValidationError as ErroEntrada
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from escolas.permissions import CoordenaEscola

from . import selectors, serializers, services
from .models import ItemCalendario


class ConsultaOuGerenciaCalendario(BasePermission):
    def has_permission(self, request: Request, view: APIView) -> bool:
        if request.method in SAFE_METHODS:
            return request.user.is_authenticated
        return CoordenaEscola().has_permission(request, view)


@method_decorator(never_cache, name="dispatch")
class ItemCalendarioViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [ConsultaOuGerenciaCalendario]
    serializer_class = serializers.ItemCalendarioSerializer

    def get_queryset(self) -> QuerySet[ItemCalendario]:
        return selectors.itens_visiveis(usuario=self.request.user)

    def create(self, request: Request) -> Response:
        entrada = serializers.NovoItemSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            item = services.registrar_item(**entrada.validated_data)
        except ValidationError as erro:
            raise ErroEntrada(erro.message_dict) from erro
        item = self.get_queryset().get(pk=item.pk)
        return Response(self.get_serializer(item).data, status=status.HTTP_201_CREATED)


class OpcoesCalendarioView(APIView):
    permission_classes = [CoordenaEscola]

    def get(self, request: Request) -> Response:
        return Response(serializers.OpcoesCalendarioSerializer(selectors.opcoes_de_cadastro()).data)


class CancelamentoView(APIView):
    permission_classes = [CoordenaEscola]

    def post(self, request: Request, pk: int) -> Response:
        entrada = serializers.CancelamentoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            aula = services.cancelar_aula(item_id=pk, **entrada.validated_data)
        except ValidationError as erro:
            raise ErroEntrada(erro.message_dict) from erro
        except ItemCalendario.DoesNotExist as erro:
            raise NotFound("Aula prevista não encontrada.") from erro
        item = selectors.itens_visiveis(usuario=request.user).get(pk=aula.pk)
        return Response(serializers.ItemCalendarioSerializer(item).data)
