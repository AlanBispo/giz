from rest_framework import serializers


class AulaDiarioSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    data = serializers.DateField()
    turma = serializers.IntegerField(source="turma_id")
    nome_turma = serializers.CharField(source="turma.nome")
    ano = serializers.IntegerField(source="turma.ano_letivo.ano")
    disciplina = serializers.IntegerField(source="disciplina_id")
    nome_disciplina = serializers.CharField(source="disciplina.nome")
    vinculo = serializers.IntegerField(default=None)
    cancelada = serializers.BooleanField()
    conteudo = serializers.CharField()
    versao = serializers.IntegerField()
    tem_chamada = serializers.BooleanField()
    tem_faltas = serializers.BooleanField()


class FiltrosDiarioSerializer(serializers.Serializer):
    turma = serializers.IntegerField(min_value=1, required=False)
    disciplina = serializers.IntegerField(min_value=1, required=False)
    de = serializers.DateField(required=False)
    ate = serializers.DateField(required=False)

    def validate(self, attrs: dict) -> dict:
        if "de" in attrs and "ate" in attrs and attrs["de"] > attrs["ate"]:
            raise serializers.ValidationError({"ate": "A data final deve ser igual ou posterior à inicial."})
        return attrs


class ConteudoSerializer(serializers.Serializer):
    conteudo = serializers.CharField(max_length=5000)
    versao = serializers.IntegerField(min_value=0)
