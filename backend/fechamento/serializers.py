from decimal import Decimal

from rest_framework import serializers


class NotaBimestralSerializer(serializers.Serializer):
    bimestre = serializers.IntegerField()
    nota = serializers.DecimalField(max_digits=6, decimal_places=2, allow_null=True)


class ApuracaoSerializer(serializers.Serializer):
    aluno_id = serializers.IntegerField(source="aluno.pk")
    aluno = serializers.CharField(source="aluno.nome_de_exibicao")
    disciplina_id = serializers.IntegerField(source="disciplina.pk")
    disciplina = serializers.CharField(source="disciplina.nome")
    ano = serializers.IntegerField(source="ano_letivo.ano")
    notas = NotaBimestralSerializer(many=True)
    pendencias = serializers.ListField(child=serializers.CharField())
    media_anual = serializers.DecimalField(max_digits=6, decimal_places=1, allow_null=True)
    recuperacao = serializers.DecimalField(max_digits=5, decimal_places=2, allow_null=True)
    nota_final = serializers.DecimalField(max_digits=6, decimal_places=1, allow_null=True)
    frequencia = serializers.DecimalField(max_digits=4, decimal_places=1, allow_null=True)
    resultado = serializers.CharField()
    recuperavel = serializers.BooleanField()
    fechado_em = serializers.DateTimeField(source="fechamento.fechado_em", allow_null=True)
    fechado_por = serializers.CharField(source="fechamento.fechado_por.nome_de_exibicao", allow_null=True)
    regra = serializers.JSONField(source="fechamento.regra", allow_null=True)


class RecuperacaoSerializer(serializers.Serializer):
    aluno = serializers.IntegerField()
    nota = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=Decimal("0"))
