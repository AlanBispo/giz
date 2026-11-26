from django.db import models


class Chamada(models.Model):
    turma = models.ForeignKey("escolas.Turma", on_delete=models.PROTECT)
    disciplina = models.ForeignKey("escolas.Disciplina", on_delete=models.PROTECT)
    data = models.DateField()
    versao = models.PositiveIntegerField(default=0, editable=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["turma", "disciplina", "data"], name="frequencia_chamada_unica",
            ),
        ]


class Frequencia(models.Model):
    chamada = models.ForeignKey(Chamada, on_delete=models.CASCADE)
    matricula = models.ForeignKey("escolas.Matricula", on_delete=models.PROTECT)
    presente = models.BooleanField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["chamada", "matricula"], name="frequencia_matricula_unica_por_chamada",
            ),
        ]
