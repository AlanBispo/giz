from rest_framework import serializers

from .models import Material, validar_url_material


class MaterialSerializer(serializers.ModelSerializer):
    nome_turma = serializers.StringRelatedField(source="turma")
    nome_disciplina = serializers.CharField(source="disciplina.nome")

    class Meta:
        model = Material
        fields = ("id", "nome_turma", "nome_disciplina", "titulo", "descricao", "url", "versao")


class DadosMaterialSerializer(serializers.ModelSerializer):
    url = serializers.CharField(max_length=2048, validators=[validar_url_material])

    class Meta:
        model = Material
        fields = ("titulo", "descricao", "url")


class NovoMaterialSerializer(DadosMaterialSerializer):
    turma = serializers.IntegerField(min_value=1)
    disciplina = serializers.IntegerField(min_value=1)

    class Meta(DadosMaterialSerializer.Meta):
        fields = (*DadosMaterialSerializer.Meta.fields, "turma", "disciplina")


class AlteracaoMaterialSerializer(DadosMaterialSerializer):
    versao = serializers.IntegerField(min_value=1)

    class Meta(DadosMaterialSerializer.Meta):
        fields = (*DadosMaterialSerializer.Meta.fields, "versao")
