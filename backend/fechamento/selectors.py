from collections.abc import Iterable
from decimal import Decimal
from typing import NamedTuple

from django.db.models import Count, Exists, OuterRef, Q, QuerySet, Sum

from atividades.models import Publicacao
from contas.models import Usuario
from escolas.models import AnoLetivo, Bimestre, Disciplina, Matricula, Turma, VinculoDocente
from frequencia.models import Frequencia
from notas.models import Nota

from .models import Fechamento, Recuperacao


class NotaBimestral(NamedTuple):
    total: Decimal
    turmas: int


def alunos_atuais_da_turma(*, turma: Turma) -> QuerySet[Usuario]:
    matriculas = Matricula.objects.filter(turma=turma, aluno_id=OuterRef("pk"), fim__isnull=True)
    return Usuario.objects.filter(Exists(matriculas), perfil=Usuario.Perfil.ALUNO).order_by(
        "first_name", "last_name", "pk",
    )


def disciplinas_das_turmas(*, turmas: Iterable[Turma]) -> QuerySet[Disciplina]:
    ids = [turma.pk for turma in turmas]
    return Disciplina.objects.filter(
        Q(pk__in=VinculoDocente.objects.filter(turma_id__in=ids).values("disciplina_id"))
        | Q(pk__in=Publicacao.objects.filter(turma_id__in=ids).values("disciplina_id")),
    ).order_by("nome", "pk")


def matriculas_do_aluno(*, aluno: Usuario) -> QuerySet[Matricula]:
    return Matricula.objects.filter(aluno=aluno).select_related("turma__ano_letivo")


def numeros_dos_bimestres(*, ano_letivo: AnoLetivo) -> list[int]:
    return list(Bimestre.objects.filter(ano_letivo=ano_letivo).order_by("numero").values_list("numero", flat=True))


def notas_por_bimestre(*, ano_letivo: AnoLetivo, alunos: list[int]) -> dict[tuple[int, int, int], NotaBimestral]:
    totais = Nota.objects.filter(
        matricula__aluno_id__in=alunos, publicacao__bimestre__ano_letivo=ano_letivo,
    ).values("matricula__aluno_id", "publicacao__disciplina_id", "publicacao__bimestre__numero").annotate(
        total=Sum("valor"), turmas=Count("matricula__turma_id", distinct=True),
    )
    return {
        (t["matricula__aluno_id"], t["publicacao__disciplina_id"], t["publicacao__bimestre__numero"]):
            NotaBimestral(t["total"], t["turmas"])
        for t in totais
    }


def presencas(*, ano_letivo: AnoLetivo, alunos: list[int]) -> dict[int, tuple[int, int]]:
    totais = Frequencia.objects.filter(
        matricula__aluno_id__in=alunos, chamada__turma__ano_letivo=ano_letivo,
    ).values("matricula__aluno_id").annotate(total=Count("pk"), presentes=Count("pk", filter=Q(presente=True)))
    return {t["matricula__aluno_id"]: (t["presentes"], t["total"]) for t in totais}


def recuperacoes(*, ano_letivo: AnoLetivo, alunos: list[int]) -> dict[tuple[int, int], Decimal]:
    registros = Recuperacao.objects.filter(ano_letivo=ano_letivo, aluno_id__in=alunos)
    return {(r.aluno_id, r.disciplina_id): r.nota for r in registros}


def fechamentos(*, ano_letivo: AnoLetivo, alunos: list[int]) -> dict[tuple[int, int], Fechamento]:
    registros = Fechamento.objects.filter(ano_letivo=ano_letivo, aluno_id__in=alunos).select_related("fechado_por")
    return {(f.aluno_id, f.disciplina_id): f for f in registros}
