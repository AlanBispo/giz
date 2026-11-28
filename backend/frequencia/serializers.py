from rest_framework import serializers


class DataChamadaSerializer(serializers.Serializer):
    data = serializers.DateField()


class MarcacaoSerializer(serializers.Serializer):
    matricula = serializers.IntegerField(min_value=1)
    presente = serializers.BooleanField()


class AlteracaoChamadaSerializer(serializers.Serializer):
    versao = serializers.IntegerField(min_value=0)
    marcacoes = MarcacaoSerializer(many=True, allow_empty=False)


class AlunoChamadaSerializer(serializers.Serializer):
    matricula = serializers.IntegerField(source="pk")
    nome = serializers.CharField(source="aluno.nome_de_exibicao")
    presente = serializers.BooleanField(allow_null=True)


class ChamadaSerializer(serializers.Serializer):
    versao = serializers.IntegerField()
    alunos = AlunoChamadaSerializer(many=True)
    aula_cancelada = serializers.BooleanField()


class FaltaSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    turma = serializers.CharField(source="chamada.turma.nome")
    disciplina = serializers.CharField(source="chamada.disciplina.nome")
    data = serializers.DateField(source="chamada.data")


class FrequenciaAlunoSerializer(FaltaSerializer):
    presente = serializers.BooleanField()


class FrequenciaTurmaSerializer(FrequenciaAlunoSerializer):
    matricula = serializers.IntegerField(source="matricula_id")
    aluno = serializers.CharField(source="matricula.aluno.nome_de_exibicao")
