from django.db import models


class Resultado(models.TextChoices):
    APROVADO = "aprovado", "Aprovado"
    APROVADO_RECUPERACAO = "aprovado_recuperacao", "Aprovado após recuperação"
    REPROVADO = "reprovado", "Reprovado"
    REPROVADO_FREQUENCIA = "reprovado_frequencia", "Reprovado por frequência"


class Recuperacao(models.Model):
    aluno = models.ForeignKey("contas.Usuario", on_delete=models.PROTECT, related_name="+")
    ano_letivo = models.ForeignKey("escolas.AnoLetivo", on_delete=models.PROTECT)
    disciplina = models.ForeignKey("escolas.Disciplina", on_delete=models.PROTECT)
    nota = models.DecimalField(max_digits=5, decimal_places=2)
    registrada_por = models.ForeignKey("contas.Usuario", on_delete=models.PROTECT, related_name="+")
    registrada_em = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["aluno", "ano_letivo", "disciplina"], name="recuperacao_unica"),
            models.CheckConstraint(condition=models.Q(nota__gte=0), name="recuperacao_nao_negativa"),
        ]


class Fechamento(models.Model):
    aluno = models.ForeignKey("contas.Usuario", on_delete=models.PROTECT, related_name="+")
    ano_letivo = models.ForeignKey("escolas.AnoLetivo", on_delete=models.PROTECT)
    disciplina = models.ForeignKey("escolas.Disciplina", on_delete=models.PROTECT)
    notas = models.JSONField()
    media_anual = models.DecimalField(max_digits=6, decimal_places=1)
    recuperacao = models.DecimalField(max_digits=5, decimal_places=2, null=True)
    nota_final = models.DecimalField(max_digits=6, decimal_places=1)
    frequencia = models.DecimalField(max_digits=4, decimal_places=1, null=True)
    regra = models.JSONField()
    resultado = models.CharField(max_length=20, choices=Resultado.choices)
    fechado_por = models.ForeignKey("contas.Usuario", on_delete=models.PROTECT, related_name="+")
    fechado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["aluno", "ano_letivo", "disciplina"], name="fechamento_unico"),
        ]
