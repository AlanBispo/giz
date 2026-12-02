from decimal import Decimal
from zoneinfo import ZoneInfo

from rest_framework import serializers

from notas.serializers import PublicacaoResumoSerializer

from .models import Questao

FUSO = ZoneInfo("America/Sao_Paulo")


class QuestaoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Questao
        fields = ("id", "ordem", "enunciado", "valor")


class ProvaSerializer(serializers.Serializer):
    abre_em = serializers.DateTimeField(default_timezone=FUSO)
    fecha_em = serializers.DateTimeField(default_timezone=FUSO)
    questoes = QuestaoSerializer(many=True, source="questoes.all")


class RespostaSerializer(serializers.Serializer):
    questao = serializers.IntegerField(source="questao_id")
    texto = serializers.CharField()
    pontos = serializers.DecimalField(max_digits=5, decimal_places=2, allow_null=True)


class EnvioSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    aluno = serializers.CharField(source="matricula.aluno.nome_de_exibicao")
    enviada_em = serializers.DateTimeField(default_timezone=FUSO)
    nota = serializers.DecimalField(max_digits=5, decimal_places=2, allow_null=True)
    respostas = RespostaSerializer(many=True, source="respostas.all")


class MeuEnvioSerializer(serializers.Serializer):
    enviada_em = serializers.DateTimeField(default_timezone=FUSO)
    respostas = RespostaSerializer(many=True, source="respostas.all")


class ProvaDoProfessorSerializer(serializers.Serializer):
    publicacao = PublicacaoResumoSerializer()
    prova = ProvaSerializer(allow_null=True)
    envios = EnvioSerializer(many=True)


class ProvaDoAlunoSerializer(serializers.Serializer):
    publicacao = PublicacaoResumoSerializer()
    abre_em = serializers.DateTimeField(default_timezone=FUSO)
    fecha_em = serializers.DateTimeField(default_timezone=FUSO)
    questoes = QuestaoSerializer(many=True)
    envio = MeuEnvioSerializer(allow_null=True)
    nota = serializers.DecimalField(max_digits=5, decimal_places=2, allow_null=True)
    pode_enviar = serializers.BooleanField()


class QuestaoInformadaSerializer(serializers.Serializer):
    enunciado = serializers.CharField(max_length=5000)
    valor = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=Decimal("0.01"))


class ProvaInformadaSerializer(serializers.Serializer):
    abre_em = serializers.DateTimeField(default_timezone=FUSO)
    fecha_em = serializers.DateTimeField(default_timezone=FUSO)
    questoes = QuestaoInformadaSerializer(many=True, allow_empty=False, max_length=50)


class RespostaInformadaSerializer(serializers.Serializer):
    questao = serializers.IntegerField(min_value=1)
    texto = serializers.CharField(max_length=5000, allow_blank=True, trim_whitespace=False)


class EnvioInformadoSerializer(serializers.Serializer):
    respostas = RespostaInformadaSerializer(many=True, allow_empty=False, max_length=50)


class PontuacaoSerializer(serializers.Serializer):
    questao = serializers.IntegerField(min_value=1)
    pontos = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=Decimal("0.00"))


class CorrecaoSerializer(serializers.Serializer):
    versao = serializers.IntegerField(min_value=1)
    pontos = PontuacaoSerializer(many=True, allow_empty=False, max_length=50)
