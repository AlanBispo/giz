from django.contrib.postgres.fields import ArrayField
from django.db import models


class Area(models.TextChoices):
    BOLETIM = "boletim", "Boletim"
    NOTAS = "notas", "Notas"
    FREQUENCIA = "frequencia", "Frequência"
    ATIVIDADES = "atividades", "Atividades e entregas"
    AVISOS = "avisos", "Avisos"


class VinculoResponsavel(models.Model):
    class Comprovacao(models.TextChoices):
        FILIACAO = "filiacao", "Filiação"
        REPRESENTACAO = "representacao", "Representação legal"

    aluno = models.ForeignKey("contas.Usuario", on_delete=models.PROTECT, related_name="+")
    responsavel = models.ForeignKey("contas.Usuario", on_delete=models.PROTECT, related_name="+")
    comprovacao = models.CharField(max_length=14, choices=Comprovacao.choices)
    referencia_identidade = models.CharField(max_length=150)
    referencia_comprovacao = models.CharField(max_length=150)
    conferido_por = models.ForeignKey("contas.Usuario", on_delete=models.PROTECT, related_name="+")
    conferido_em = models.DateTimeField(auto_now_add=True)
    encerrado_por = models.ForeignKey("contas.Usuario", null=True, on_delete=models.PROTECT, related_name="+")
    encerrado_em = models.DateTimeField(null=True)
    bloqueios = ArrayField(models.CharField(max_length=10, choices=Area.choices), default=list, blank=True)
    referencia_restricao = models.CharField(max_length=150, blank=True)
    restricao_por = models.ForeignKey("contas.Usuario", null=True, on_delete=models.PROTECT, related_name="+")
    restricao_em = models.DateTimeField(null=True)
    fundamento_continuidade = models.CharField(max_length=500, blank=True)
    revisado_por = models.ForeignKey("contas.Usuario", null=True, on_delete=models.PROTECT, related_name="+")
    revisado_em = models.DateTimeField(null=True)

    class Meta:
        ordering = ["pk"]
        constraints = [
            models.UniqueConstraint(fields=["aluno", "responsavel"], name="responsavel_vinculo_unico"),
            models.CheckConstraint(
                condition=models.Q(bloqueios__contained_by=Area.values),
                name="responsavel_areas_validas",
            ),
        ]
