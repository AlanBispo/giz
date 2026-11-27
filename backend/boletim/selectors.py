from django.db.models import Exists, F, OuterRef, Q, QuerySet, Sum

from atividades.models import Publicacao
from contas.models import Usuario
from escolas.models import Matricula, Turma
from notas.selectors import notas_visiveis


def alunos_da_turma(*, turma: Turma) -> QuerySet[Usuario]:
    matriculas = Matricula.objects.filter(turma=turma, aluno_id=OuterRef("pk"))
    return Usuario.objects.filter(Exists(matriculas), perfil=Usuario.Perfil.ALUNO).order_by(
        "first_name", "last_name", "pk",
    )


def turmas_do_aluno(*, aluno: Usuario) -> QuerySet[Turma]:
    matriculas = Matricula.objects.filter(aluno=aluno, turma_id=OuterRef("pk"))
    return Turma.objects.filter(Exists(matriculas)).select_related("ano_letivo")


def totais_por_bimestre(*, usuario: Usuario, turma: Turma | None) -> QuerySet:
    notas = notas_visiveis(usuario=usuario)
    if turma is not None:
        notas = notas.filter(matricula__turma=turma)

    return (
        notas.values(
            "matricula_id",
            turma=F("matricula__turma__nome"),
            inicio=F("matricula__inicio"),
            fim=F("matricula__fim"),
            ano=F("publicacao__bimestre__ano_letivo__ano"),
            disciplina=F("publicacao__disciplina__nome"),
            bimestre=F("publicacao__bimestre__numero"),
            primeiro_nome=F("matricula__aluno__first_name"),
            sobrenome=F("matricula__aluno__last_name"),
            usuario=F("matricula__aluno__username"),
        )
        .annotate(
            atividades=Sum("valor", filter=Q(publicacao__tipo=Publicacao.Tipo.ATIVIDADE)),
            prova=Sum("valor", filter=Q(publicacao__tipo=Publicacao.Tipo.PROVA)),
            nota=Sum("valor"),
        )
        .order_by("-ano", "turma", "primeiro_nome", "sobrenome", "matricula_id", "disciplina", "bimestre")
    )
