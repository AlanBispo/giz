from rest_framework import serializers


def _percentual() -> serializers.DecimalField:
    return serializers.DecimalField(max_digits=4, decimal_places=1, allow_null=True)


class FiltroSerializer(serializers.Serializer):
    bimestre = serializers.IntegerField(required=False, min_value=1)


class DesempenhoSerializer(serializers.Serializer):
    notas_lancadas = serializers.IntegerField()
    notas_esperadas = serializers.IntegerField()
    cobertura = _percentual()
    pontos_obtidos = serializers.DecimalField(max_digits=9, decimal_places=2)
    pontos_possiveis = serializers.DecimalField(max_digits=9, decimal_places=2)
    aproveitamento = _percentual()
    situacao = serializers.CharField()


class FrequenciaSerializer(serializers.Serializer):
    aulas = serializers.IntegerField()
    marcacoes_registradas = serializers.IntegerField()
    marcacoes_esperadas = serializers.IntegerField()
    cobertura = _percentual()
    presencas = serializers.IntegerField()
    faltas = serializers.IntegerField()
    taxa_presenca = _percentual()
    situacao = serializers.CharField()


class IndicadoresSerializer(serializers.Serializer):
    desempenho = DesempenhoSerializer()
    frequencia = FrequenciaSerializer()


class IndicadoresDaDisciplinaSerializer(IndicadoresSerializer):
    disciplina_id = serializers.IntegerField()
    disciplina = serializers.CharField()


class PainelDaDiretoriaSerializer(serializers.Serializer):
    turma = serializers.CharField()
    ano = serializers.IntegerField()
    bimestre = serializers.IntegerField(allow_null=True)
    hoje = serializers.DateField()
    disciplinas = IndicadoresDaDisciplinaSerializer(many=True)
    turma_toda = IndicadoresSerializer()
