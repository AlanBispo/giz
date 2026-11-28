from django.db.models import Count, Q

from contas.models import Usuario
from escolas.models import AnoLetivo, Matricula, Turma
from frequencia.models import Frequencia

RELACOES = ("aluno", "turma__ano_letivo", "transferida_de__turma", "transferida_para__turma")


def matriculas_do_aluno(*, aluno: Usuario, ano_letivo: AnoLetivo | None = None) -> list[Matricula]:
    matriculas = Matricula.objects.filter(aluno=aluno).select_related(*RELACOES).order_by("pk")
    if ano_letivo is not None:
        matriculas = matriculas.filter(turma__ano_letivo=ano_letivo)
    return list(matriculas)


def matriculas_da_turma(*, turma: Turma) -> list[Matricula]:
    return list(
        Matricula.objects.filter(turma=turma, aluno__perfil=Usuario.Perfil.ALUNO).select_related(*RELACOES).order_by("pk")
    )


def chamadas_por_disciplina(*, aluno: Usuario, ano_letivo: AnoLetivo) -> dict[int, dict]:
    totais = Frequencia.objects.filter(
        matricula__aluno=aluno, chamada__turma__ano_letivo=ano_letivo,
    ).values("chamada__disciplina_id").annotate(aulas=Count("pk"), faltas=Count("pk", filter=Q(presente=False)))
    return {t["chamada__disciplina_id"]: t for t in totais}


def turmas_abertas_no_ano(*, ano_letivo: AnoLetivo, exceto: Turma) -> dict[int, str]:
    matriculas = Matricula.objects.filter(turma__ano_letivo=ano_letivo, fim__isnull=True).exclude(turma=exceto)
    return dict(matriculas.order_by("pk").values_list("aluno_id", "turma__nome"))
