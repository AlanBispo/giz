from datetime import date

from django.db.models import OuterRef, QuerySet, Subquery

from contas.models import Usuario
from escolas.models import Matricula, Turma

from .models import Chamada, Frequencia


def alunos_da_chamada(*, turma_id: int, disciplina_id: int, data: date) -> QuerySet[Matricula]:
    chamada = Chamada.objects.filter(turma_id=turma_id, disciplina_id=disciplina_id, data=data)
    marcacao = Frequencia.objects.filter(
        chamada_id=Subquery(chamada.values("pk")), matricula_id=OuterRef("pk"),
    )
    return (
        Matricula.objects.filter(turma_id=turma_id).vigentes_em(data=data)
        .select_related("aluno")
        .annotate(
            versao_chamada=Subquery(chamada.values("versao")),
            presente=Subquery(marcacao.values("presente")),
        )
        .order_by("aluno__first_name", "aluno__last_name", "pk")
    )


def frequencia_do_aluno(*, aluno: Usuario) -> QuerySet[Frequencia]:
    return Frequencia.objects.filter(matricula__aluno=aluno).select_related(
        "chamada__turma", "chamada__disciplina",
    ).order_by("-chamada__data", "chamada__turma__nome", "chamada__disciplina__nome", "pk")


def faltas_do_aluno(*, aluno: Usuario) -> QuerySet[Frequencia]:
    return frequencia_do_aluno(aluno=aluno).filter(presente=False)


def frequencia_da_turma(*, turma: Turma) -> QuerySet[Frequencia]:
    return Frequencia.objects.filter(chamada__turma=turma).select_related(
        "matricula__aluno", "chamada__turma", "chamada__disciplina",
    ).order_by(
        "-chamada__data", "chamada__disciplina__nome",
        "matricula__aluno__first_name", "matricula__aluno__last_name", "matricula_id",
    )
