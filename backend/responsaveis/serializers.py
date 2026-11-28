from rest_framework import serializers

from atividades.models import Publicacao
from atividades.serializers import PublicacaoSerializer
from contas.validators import LIMITE_SENHA, validar_email_normalizado
from notas.models import Nota
from notas.serializers import NotaConsultaSerializer, PublicacaoResumoSerializer

from .models import Area, VinculoResponsavel
from .selectors import (
    alunos_para_vinculo, areas_permitidas, exige_revisao, responsaveis_para_vinculo,
)


class ContaResponsavelSerializer(serializers.Serializer):
    nome = serializers.CharField(max_length=150)
    email = serializers.EmailField(max_length=254, validators=[validar_email_normalizado])
    senha = serializers.CharField(max_length=LIMITE_SENHA, trim_whitespace=False, write_only=True)


class NovoVinculoSerializer(serializers.Serializer):
    aluno = serializers.PrimaryKeyRelatedField(queryset=alunos_para_vinculo())
    responsavel = serializers.PrimaryKeyRelatedField(queryset=responsaveis_para_vinculo())
    comprovacao = serializers.ChoiceField(choices=VinculoResponsavel.Comprovacao.choices)
    referencia_identidade = serializers.CharField(max_length=150)
    referencia_comprovacao = serializers.CharField(max_length=150)
    nascimento_conferido = serializers.DateField()


class AtualizacaoVinculoSerializer(serializers.Serializer):
    acao = serializers.ChoiceField(choices=("encerrar", "restricao", "continuar"))
    bloqueios = serializers.ListField(child=serializers.ChoiceField(choices=Area.values), max_length=len(Area.values), required=False)
    referencia_restricao = serializers.CharField(max_length=150, required=False)
    restricao_base = serializers.DateTimeField(allow_null=True, required=False)
    fundamento_continuidade = serializers.CharField(max_length=500, required=False)

    def validate(self, attrs: dict) -> dict:
        if attrs["acao"] == "restricao" and "restricao_base" not in attrs:
            raise serializers.ValidationError({"restricao_base": "Informe a versão consultada da restrição."})
        return attrs


class PessoaVinculoSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nome = serializers.CharField(source="nome_de_exibicao")
    email = serializers.EmailField()


class AlunoParaVinculoSerializer(PessoaVinculoSerializer):
    data_nascimento = serializers.DateField(allow_null=True)


class VinculoGestaoSerializer(serializers.ModelSerializer):
    aluno = AlunoParaVinculoSerializer()
    responsavel = PessoaVinculoSerializer()
    conferido_por = serializers.PrimaryKeyRelatedField(read_only=True)
    nome_conferente = serializers.CharField(source="conferido_por.nome_de_exibicao", read_only=True)
    encerrado_por = serializers.PrimaryKeyRelatedField(read_only=True)
    restricao_por = serializers.PrimaryKeyRelatedField(read_only=True)
    revisado_por = serializers.PrimaryKeyRelatedField(read_only=True)
    exige_revisao = serializers.SerializerMethodField()

    class Meta:
        model = VinculoResponsavel
        fields = (
            "id", "aluno", "responsavel", "comprovacao", "referencia_identidade", "referencia_comprovacao",
            "conferido_por", "nome_conferente", "conferido_em", "encerrado_por", "encerrado_em",
            "bloqueios", "referencia_restricao", "restricao_por", "restricao_em",
            "fundamento_continuidade", "revisado_por", "revisado_em", "exige_revisao",
        )


    def get_exige_revisao(self, vinculo: VinculoResponsavel) -> bool:
        return exige_revisao(vinculo=vinculo)


class AlunoAcompanhadoSerializer(serializers.Serializer):
    id = serializers.IntegerField(source="aluno_id")
    nome = serializers.CharField(source="aluno.nome_de_exibicao")
    areas = serializers.SerializerMethodField()

    def get_areas(self, vinculo: VinculoResponsavel) -> list[str]:
        return sorted(areas_permitidas(vinculo=vinculo))


class PublicacaoNotaAcompanhadaSerializer(PublicacaoResumoSerializer):
    class Meta:
        model = Publicacao
        fields = ("titulo", "tipo", "data", "nome_turma", "nome_disciplina")


class NotaAcompanhadaSerializer(NotaConsultaSerializer):
    publicacao = PublicacaoNotaAcompanhadaSerializer()

    class Meta:
        model = Nota
        fields = ("id", "publicacao", "valor")


class AtividadeAcompanhadaSerializer(PublicacaoSerializer):
    corrigida = serializers.SerializerMethodField()

    class Meta:
        model = PublicacaoSerializer.Meta.model
        fields = (
            "id", "titulo", "descricao", "data", "tipo", "nome_turma", "nome_disciplina",
            "numero_bimestre", "prazo_entrega", "enviada_em", "corrigida",
        )

    def get_corrigida(self, atividade: Publicacao) -> bool:
        return atividade.nota_aluno is not None
