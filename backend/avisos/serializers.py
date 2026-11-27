from rest_framework import serializers

from escolas.models import Turma

from .models import Aviso


class NovoAvisoSerializer(serializers.Serializer):
    titulo = serializers.CharField(max_length=150)
    mensagem = serializers.CharField(max_length=5000)
    data = serializers.DateField()
    geral = serializers.BooleanField()
    turmas = serializers.PrimaryKeyRelatedField(many=True, queryset=Turma.objects.all())


class AvisoSerializer(serializers.ModelSerializer):
    nomes_turmas = serializers.ListField(child=serializers.CharField(), read_only=True)

    class Meta:
        model = Aviso
        fields = ("id", "titulo", "mensagem", "data", "geral", "nomes_turmas")


class AvisoResumoSerializer(AvisoSerializer):
    class Meta(AvisoSerializer.Meta):
        fields = ("id", "titulo", "data", "geral", "nomes_turmas")
