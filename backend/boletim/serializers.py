from rest_framework import serializers

from frequencia.serializers import FrequenciaAlunoSerializer


class LinhaBoletimSerializer(serializers.Serializer):
    matricula = serializers.IntegerField(source="matricula_id")
    aluno = serializers.CharField()
    turma = serializers.CharField()
    inicio = serializers.DateField(allow_null=True)
    fim = serializers.DateField(allow_null=True)
    ano = serializers.IntegerField()
    disciplina = serializers.CharField()
    bimestre = serializers.IntegerField()
    atividades = serializers.DecimalField(max_digits=5, decimal_places=2, allow_null=True)
    prova = serializers.DecimalField(max_digits=5, decimal_places=2, allow_null=True)
    nota = serializers.DecimalField(max_digits=6, decimal_places=2)
    situacao = serializers.CharField()


class TurmaBoletimSerializer(serializers.Serializer):
    nome = serializers.CharField()
    ano = serializers.IntegerField(source="ano_letivo.ano")


class AlunoBoletimSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nome = serializers.CharField(source="nome_de_exibicao")
    email = serializers.EmailField()


class BoletimSerializer(serializers.Serializer):
    escola = serializers.CharField()
    aluno = serializers.CharField(required=False)
    turmas = TurmaBoletimSerializer(many=True, required=False)
    media_minima = serializers.DecimalField(max_digits=5, decimal_places=2)
    linhas = LinhaBoletimSerializer(many=True)
    frequencia = FrequenciaAlunoSerializer(many=True, required=False)
