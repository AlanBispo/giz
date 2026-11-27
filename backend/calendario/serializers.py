from rest_framework import serializers

from escolas.models import Bimestre, Disciplina, Turma
from escolas.serializers import BimestreSerializer, DisciplinaSerializer, TurmaSerializer

from .models import ItemCalendario


class ItemCalendarioSerializer(serializers.ModelSerializer):
    ano = serializers.IntegerField(source="bimestre.ano_letivo.ano")
    numero_bimestre = serializers.IntegerField(source="bimestre.numero")
    nome_turma = serializers.CharField(source="turma.nome", allow_null=True)
    nome_disciplina = serializers.CharField(source="disciplina.nome", allow_null=True)
    eh_reposicao = serializers.SerializerMethodField()
    data_original = serializers.DateField(allow_null=True)
    reposicao_em = serializers.DateField(allow_null=True)
    reposicao_cancelada = serializers.SerializerMethodField()
    chamada_registrada = serializers.BooleanField()

    class Meta:
        model = ItemCalendario
        fields = (
            "id", "tipo", "data", "ano", "numero_bimestre", "nome_turma", "nome_disciplina", "titulo",
            "cancelada", "eh_reposicao", "data_original", "reposicao_em", "reposicao_cancelada",
            "chamada_registrada",
        )
        read_only_fields = fields

    def get_eh_reposicao(self, item: ItemCalendario) -> bool:
        return item.reposicao_de_id is not None

    def get_reposicao_cancelada(self, item: ItemCalendario) -> bool:
        return bool(item.reposicao_em and item.reposicao.cancelada)


class NovoItemSerializer(serializers.Serializer):
    tipo = serializers.ChoiceField(choices=ItemCalendario.Tipo.choices)
    bimestre = serializers.PrimaryKeyRelatedField(queryset=Bimestre.objects.all())
    data = serializers.DateField()
    turma = serializers.PrimaryKeyRelatedField(queryset=Turma.objects.all(), required=False, allow_null=True)
    disciplina = serializers.PrimaryKeyRelatedField(
        queryset=Disciplina.objects.all(), required=False, allow_null=True,
    )
    titulo = serializers.CharField(max_length=150, required=False, allow_blank=True)


class CancelamentoSerializer(serializers.Serializer):
    data_reposicao = serializers.DateField(required=False)
    bimestre_reposicao = serializers.PrimaryKeyRelatedField(queryset=Bimestre.objects.all(), required=False)


class OpcoesCalendarioSerializer(serializers.Serializer):
    bimestres = BimestreSerializer(many=True)
    turmas = TurmaSerializer(many=True)
    disciplinas = DisciplinaSerializer(many=True)
