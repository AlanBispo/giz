from datetime import date
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import DateField, ExpressionWrapper, F, OuterRef, Q, Value
from django.utils import timezone


class Escola(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    nome = models.CharField(max_length=150)
    media_minima = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("5.0"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    pontos_atividades = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("5.0"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    pontos_prova = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("5.0"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    dias_lancamento_notas = models.PositiveSmallIntegerField(
        default=7, validators=[MinValueValidator(1), MaxValueValidator(90)],
    )

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(id=1), name="escola_unica"),
            models.CheckConstraint(
                condition=models.Q(
                    media_minima__gte=0, pontos_atividades__gte=0, pontos_prova__gte=0
                ),
                name="escola_regras_nao_negativas",
            ),
            models.CheckConstraint(
                condition=models.Q(dias_lancamento_notas__range=(1, 90)),
                name="escola_prazo_de_lancamento_valido",
            ),
        ]

    def __str__(self) -> str:
        return self.nome


class AnoLetivo(models.Model):
    ano = models.PositiveSmallIntegerField(
        unique=True, validators=[MinValueValidator(1), MaxValueValidator(9999)]
    )

    class Meta:
        ordering = ["-ano"]
        verbose_name_plural = "anos letivos"

    def __str__(self) -> str:
        return str(self.ano)


class Bimestre(models.Model):
    ano_letivo = models.ForeignKey(AnoLetivo, on_delete=models.PROTECT)
    numero = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(4)]
    )

    class Meta:
        ordering = ["-ano_letivo__ano", "numero"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(numero__range=(1, 4)), name="bimestre_numero_valido"
            ),
            models.UniqueConstraint(
                fields=["ano_letivo", "numero"], name="bimestre_unico_por_ano"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.numero}º bimestre de {self.ano_letivo}"


class Turma(models.Model):
    ano_letivo = models.ForeignKey(AnoLetivo, on_delete=models.PROTECT)
    nome = models.CharField(max_length=100)

    class Meta:
        ordering = ["-ano_letivo__ano", "nome", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["ano_letivo", "nome"], name="turma_unica_por_ano"),
        ]

    def __str__(self) -> str:
        return f"{self.nome} ({self.ano_letivo})"


class Disciplina(models.Model):
    nome = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ["nome"]

    def __str__(self) -> str:
        return self.nome


class VinculoDocente(models.Model):
    professor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    turma = models.ForeignKey(Turma, on_delete=models.PROTECT)
    disciplina = models.ForeignKey(Disciplina, on_delete=models.PROTECT)

    class Meta:
        ordering = ["pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["professor", "turma", "disciplina"], name="vinculo_docente_unico"
            ),
        ]


def data_local_da_publicacao() -> date:
    return timezone.localdate(timezone=ZoneInfo("America/Sao_Paulo"))


class MatriculaQuerySet(models.QuerySet):
    def vigentes_em(self, *, data: date | F | OuterRef) -> "MatriculaQuerySet":
        return self.filter(
            Q(inicio__isnull=True) | Q(inicio__lte=data),
            Q(fim__isnull=True) | Q(fim__gt=data),
        )

    def para_publicacao(self, *, data: OuterRef | Value) -> "MatriculaQuerySet":
        data_publicacao = ExpressionWrapper(data, output_field=DateField())
        return self.alias(data_publicacao=data_publicacao).filter(
            Q(inicio__isnull=True) | Q(inicio__lte=data),
            Q(data_publicacao__isnull=True) | Q(fim__isnull=True) | Q(fim__gt=data),
        )


class Matricula(models.Model):
    aluno = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    turma = models.ForeignKey(Turma, on_delete=models.PROTECT)
    inicio = models.DateField(null=True, blank=True)
    fim = models.DateField(null=True, blank=True)
    transferida_de = models.OneToOneField(
        "self", on_delete=models.PROTECT, null=True, editable=False, related_name="transferida_para",
    )

    objects = MatriculaQuerySet.as_manager()

    class Meta:
        ordering = ["pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["aluno", "turma"], condition=Q(inicio__isnull=True),
                name="matricula_inicial_unica_por_turma",
            ),
            models.UniqueConstraint(
                fields=["aluno", "turma", "inicio"], name="matricula_unica_por_inicio",
            ),
            models.CheckConstraint(
                condition=Q(inicio__isnull=True) | Q(fim__isnull=True) | Q(inicio__lt=F("fim")),
                name="matricula_periodo_valido",
            ),
        ]
