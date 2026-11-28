from django.db import models
from django.db.models import Q


class ItemCalendario(models.Model):
    class Tipo(models.TextChoices):
        DIA_LETIVO = "dia_letivo", "Dia letivo"
        EVENTO = "evento", "Evento"
        AULA = "aula", "Aula prevista"

    tipo = models.CharField(max_length=10, choices=Tipo.choices)
    bimestre = models.ForeignKey("escolas.Bimestre", on_delete=models.PROTECT)
    data = models.DateField()
    turma = models.ForeignKey("escolas.Turma", null=True, blank=True, on_delete=models.PROTECT)
    disciplina = models.ForeignKey("escolas.Disciplina", null=True, blank=True, on_delete=models.PROTECT)
    titulo = models.CharField(max_length=150, blank=True)
    cancelada = models.BooleanField(default=False)
    reposicao_de = models.OneToOneField(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="reposicao",
    )

    class Meta:
        ordering = ["data", "pk"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(tipo="dia_letivo", turma__isnull=True, disciplina__isnull=True, titulo="")
                    | (Q(tipo="evento", disciplina__isnull=True) & ~Q(titulo=""))
                    | Q(tipo="aula", turma__isnull=False, disciplina__isnull=False, titulo="")
                ),
                name="calendario_item_campos_validos",
            ),
            models.CheckConstraint(
                condition=Q(tipo="aula") | Q(cancelada=False, reposicao_de__isnull=True),
                name="calendario_so_aula_pode_ser_cancelada",
            ),
            models.UniqueConstraint(
                fields=["data"], condition=Q(tipo="dia_letivo"), name="calendario_dia_letivo_unico",
            ),
            models.UniqueConstraint(
                fields=["turma", "disciplina", "data"], condition=Q(tipo="aula"), name="calendario_aula_unica",
            ),
        ]
