from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import mixins, status, viewsets
from rest_framework.exceptions import APIException, NotFound
from rest_framework.exceptions import ValidationError as ErroEntrada
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer

from atividades.permissions import ProfessorOuAlunoEmLeitura

from . import serializers, services
from .models import Material
from .selectors import materiais_visiveis


class ConflitoMaterial(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "O material mudou. Abra a versão atual antes de tentar novamente."
    default_code = "material_desatualizado"


@method_decorator(never_cache, name="dispatch")
class MaterialViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [ProfessorOuAlunoEmLeitura]
    serializer_class = serializers.MaterialSerializer
    lookup_value_converter = "int"

    def get_queryset(self) -> QuerySet[Material]:
        return materiais_visiveis(usuario=self.request.user)

    def get_serializer_class(self) -> type[BaseSerializer]:
        if self.request.method == "POST":
            return serializers.NovoMaterialSerializer
        if self.request.method == "PATCH":
            return serializers.AlteracaoMaterialSerializer
        return serializers.MaterialSerializer

    def create(self, request: Request) -> Response:
        entrada = self.get_serializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            material = services.publicar_material(professor=request.user, **entrada.validated_data)
        except ValidationError as erro:
            raise ErroEntrada(erro.message_dict) from erro
        return Response(serializers.MaterialSerializer(material).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request: Request, pk: int) -> Response:
        entrada = self.get_serializer(data=request.data, partial=True)
        entrada.is_valid(raise_exception=True)
        alteracoes = dict(entrada.validated_data)
        versao = alteracoes.pop("versao", None)
        if versao is None:
            raise ErroEntrada({"versao": "Informe a versão do material."})
        try:
            material = services.atualizar_material(
                professor=request.user, material_id=pk, versao=versao, alteracoes=alteracoes,
            )
        except Material.DoesNotExist as erro:
            raise NotFound() from erro
        except services.MaterialDesatualizado as erro:
            raise ConflitoMaterial() from erro
        return Response(serializers.MaterialSerializer(material).data)
