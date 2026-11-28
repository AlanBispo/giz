from rest_framework import serializers


def _decimal(casas: int = 1) -> serializers.DecimalField:
    return serializers.DecimalField(max_digits=6, decimal_places=casas, allow_null=True)


class AlunoSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nome = serializers.CharField()
    data_nascimento = serializers.DateField(allow_null=True)


class MatriculaSerializer(serializers.Serializer):
    turma = serializers.CharField()
    inicio = serializers.DateField(allow_null=True)
    fim = serializers.DateField(allow_null=True)
    transferido_de = serializers.CharField(allow_null=True)
    transferido_para = serializers.CharField(allow_null=True)


class NotaBimestralSerializer(serializers.Serializer):
    bimestre = serializers.IntegerField()
    nota = _decimal(2)


class DisciplinaDaFichaSerializer(serializers.Serializer):
    disciplina = serializers.CharField()
    notas = NotaBimestralSerializer(many=True)
    media_anual = _decimal()
    recuperacao = _decimal(2)
    nota_final = _decimal()
    aulas = serializers.IntegerField()
    faltas = serializers.IntegerField()
    resultado = serializers.CharField(allow_null=True)
    fechado_em = serializers.DateTimeField(allow_null=True)


class FichaIndividualSerializer(serializers.Serializer):
    escola = serializers.CharField()
    aluno = AlunoSerializer()
    ano = serializers.IntegerField()
    matriculas = MatriculaSerializer(many=True)
    saida = serializers.DateField(allow_null=True)
    bimestres = serializers.ListField(child=serializers.IntegerField())
    disciplinas = DisciplinaDaFichaSerializer(many=True)
    frequencia = _decimal()
    resultado_final = serializers.CharField(allow_null=True)
    faltantes = serializers.ListField(child=serializers.CharField())


class DisciplinaSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nome = serializers.CharField()


class ResultadoDaAtaSerializer(serializers.Serializer):
    disciplina_id = serializers.IntegerField()
    nota_final = _decimal()
    resultado = serializers.CharField(allow_null=True)


class AlunoDaAtaSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nome = serializers.CharField()
    matricula = MatriculaSerializer()
    resultados = ResultadoDaAtaSerializer(many=True)
    resultado_final = serializers.CharField(allow_null=True)


class AtaSerializer(serializers.Serializer):
    escola = serializers.CharField()
    turma = serializers.CharField()
    ano = serializers.IntegerField()
    disciplinas = DisciplinaSerializer(many=True)
    alunos = AlunoDaAtaSerializer(many=True)
    faltantes = serializers.ListField(child=serializers.CharField())


class DisciplinaDoHistoricoSerializer(serializers.Serializer):
    disciplina = serializers.CharField()
    nota_final = _decimal()
    frequencia = _decimal()
    resultado = serializers.CharField(allow_null=True)


class AnoDoHistoricoSerializer(serializers.Serializer):
    ano = serializers.IntegerField()
    matriculas = MatriculaSerializer(many=True)
    saida = serializers.DateField(allow_null=True)
    disciplinas = DisciplinaDoHistoricoSerializer(many=True)
    resultado_final = serializers.CharField(allow_null=True)


class HistoricoSerializer(serializers.Serializer):
    escola = serializers.CharField()
    aluno = AlunoSerializer()
    anos = AnoDoHistoricoSerializer(many=True)
    observacao = serializers.CharField()
    faltantes = serializers.ListField(child=serializers.CharField())


class PeriodoDoHistoricoSerializer(serializers.Serializer):
    de = serializers.IntegerField(required=False, min_value=1, max_value=9999)
    ate = serializers.IntegerField(required=False, min_value=1, max_value=9999)

    def validate(self, dados: dict) -> dict:
        if "de" in dados and "ate" in dados and dados["de"] > dados["ate"]:
            raise serializers.ValidationError({"ate": "O ano final deve ser igual ou posterior ao inicial."})
        return dados
