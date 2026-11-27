from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import mixins, status, viewsets
from rest_framework.exceptions import ValidationError as ErroEntrada
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from contas.models import Usuario
from escolas.permissions import CoordenaEscola

from .models import Aviso
from .selectors import avisos_visiveis
from .serializers import AvisoResumoSerializer, AvisoSerializer, NovoAvisoSerializer
from .services import publicar_aviso


class PodeConsultarOuPublicarAviso(BasePermission):
    def has_permission(self, request: Request, view: APIView) -> bool:
        return CoordenaEscola().has_permission(request, view) or (
            request.method in SAFE_METHODS and request.user.is_authenticated
            and request.user.perfil in (Usuario.Perfil.ALUNO, Usuario.Perfil.RESPONSAVEL)
        )


@method_decorator(never_cache, name="dispatch")
class AvisoViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [PodeConsultarOuPublicarAviso]
    serializer_class = AvisoSerializer
    lookup_value_converter = "int"

    def get_serializer_class(self) -> type[AvisoSerializer]:
        return AvisoResumoSerializer if self.action == "list" else AvisoSerializer

    def get_queryset(self) -> QuerySet[Aviso]:
        return avisos_visiveis(usuario=self.request.user)

    def create(self, request: Request) -> Response:
        entrada = NovoAvisoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            aviso = publicar_aviso(**entrada.validated_data)
        except ValidationError as erro:
            raise ErroEntrada(erro.message_dict) from erro
        return Response(self.get_serializer(self.get_queryset().get(pk=aviso.pk)).data, status=status.HTTP_201_CREATED)
