from rest_framework import serializers


class FiltroSerializer(serializers.Serializer):
    turma = serializers.IntegerField(required=False, min_value=1)
    disciplina = serializers.IntegerField(required=False, min_value=1)
    professor = serializers.IntegerField(required=False, min_value=1)
    de = serializers.DateField(required=False)
    ate = serializers.DateField(required=False)

    def validate(self, dados: dict) -> dict:
        if "de" in dados and "ate" in dados and dados["de"] > dados["ate"]:
            raise serializers.ValidationError({"ate": "A data final deve ser igual ou posterior à inicial."})
        return dados


class ItemSerializer(serializers.Serializer):
    data = serializers.DateField()
    turma_id = serializers.IntegerField()
    turma = serializers.CharField()
    disciplina_id = serializers.IntegerField()
    disciplina = serializers.CharField()
    professores = serializers.ListField(child=serializers.CharField())
    esperadas = serializers.IntegerField()


class ChamadaPendenteSerializer(ItemSerializer):
    aula_id = serializers.IntegerField()
    reposicao_de = serializers.DateField(allow_null=True)
    registradas = serializers.IntegerField()
    situacao = serializers.CharField()


class NotaAtrasadaSerializer(ItemSerializer):
    publicacao_id = serializers.IntegerField()
    titulo = serializers.CharField()
    tipo = serializers.CharField()
    prazo_lancamento = serializers.DateField()
    bimestre = serializers.IntegerField()
    lancadas = serializers.IntegerField()


class PainelSerializer(serializers.Serializer):
    hoje = serializers.DateField()
    de = serializers.DateField(allow_null=True)
    dias_lancamento_notas = serializers.IntegerField()
    chamadas = ChamadaPendenteSerializer(many=True)
    notas = NotaAtrasadaSerializer(many=True)
