from atividades.selectors import publicacoes_visiveis
from boletim.serializers import BoletimSerializer
from boletim.services import consultar_boletim
from escolas.models import Escola
from fechamento.serializers import ApuracaoSerializer
from fechamento.services import apuracao_do_aluno
from frequencia.selectors import frequencia_do_aluno
from frequencia.serializers import FrequenciaAlunoSerializer
from notas.selectors import notas_visiveis

from .models import Area, VinculoResponsavel
from .selectors import areas_permitidas
from .serializers import AtividadeAcompanhadaSerializer, NotaAcompanhadaSerializer


def consultar_acompanhamento(*, vinculo: VinculoResponsavel) -> dict:
    aluno = vinculo.aluno
    permitido = areas_permitidas(vinculo=vinculo)
    dados = {"aluno": {"id": aluno.pk, "nome": aluno.nome_de_exibicao}}
    if Area.BOLETIM in permitido:
        try:
            boletim = consultar_boletim(usuario=aluno)
        except Escola.DoesNotExist:
            dados["boletim"] = None
        else:
            boletim.pop("frequencia", None)
            dados["boletim"] = BoletimSerializer(boletim).data
            if Area.FREQUENCIA in permitido:
                dados["resultado_anual"] = ApuracaoSerializer(apuracao_do_aluno(aluno=aluno), many=True).data
    if Area.NOTAS in permitido:
        dados["notas"] = NotaAcompanhadaSerializer(notas_visiveis(usuario=aluno), many=True).data
    if Area.FREQUENCIA in permitido:
        dados["frequencia"] = FrequenciaAlunoSerializer(frequencia_do_aluno(aluno=aluno), many=True).data
    if Area.ATIVIDADES in permitido:
        dados["atividades"] = AtividadeAcompanhadaSerializer(publicacoes_visiveis(usuario=aluno), many=True).data
    return dados
