from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from escolas.models import Bimestre, Turma, data_local_da_publicacao
from escolas.permissions import DirigeEscola

from .selectors import indicadores_da_turma
from .serializers import FiltroSerializer, PainelDaDiretoriaSerializer


@method_decorator(never_cache, name="dispatch")
class IndicadoresDaTurmaView(APIView):
    permission_classes = [DirigeEscola]

    def get(self, request: Request, pk: int) -> Response:
        turma = get_object_or_404(Turma.objects.select_related("ano_letivo"), pk=pk)
        filtro = FiltroSerializer(data=request.query_params)
        filtro.is_valid(raise_exception=True)
        bimestre = None
        if "bimestre" in filtro.validated_data:
            bimestre = get_object_or_404(Bimestre, pk=filtro.validated_data["bimestre"], ano_letivo=turma.ano_letivo)
        dados = indicadores_da_turma(turma=turma, bimestre=bimestre, hoje=data_local_da_publicacao())
        return Response(PainelDaDiretoriaSerializer(dados).data)
