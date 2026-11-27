from datetime import date

from django.db.models import Case, Exists, F, OuterRef, Q, QuerySet, When

from contas.models import Usuario
from escolas.models import Bimestre, Disciplina, Matricula, Turma, VinculoDocente
from frequencia.models import Chamada

from .models import ItemCalendario


def aula_prevista(*, turma_id: int, disciplina_id: int, data: date) -> QuerySet[ItemCalendario]:
    return ItemCalendario.objects.filter(
        tipo=ItemCalendario.Tipo.AULA, turma_id=turma_id, disciplina_id=disciplina_id, data=data,
    )


def itens_visiveis(*, usuario: Usuario) -> QuerySet[ItemCalendario]:
    chamada = Chamada.objects.filter(
        turma_id=OuterRef("turma_id"), disciplina_id=OuterRef("disciplina_id"), data=OuterRef("data"),
        versao__gt=0,
    )
    itens = ItemCalendario.objects.select_related(
        "bimestre__ano_letivo", "turma", "disciplina", "reposicao",
    ).annotate(
        chamada_registrada=Exists(chamada),
        data_original=F("reposicao_de__data"),
        reposicao_em=F("reposicao__data"),
    )

    if usuario.perfil == Usuario.Perfil.ALUNO:
        matriculas = Matricula.objects.filter(aluno=usuario)
        matriculas_da_turma = matriculas.filter(turma_id=OuterRef("turma_id"))
        turma_do_item = matriculas_da_turma.vigentes_em(data=OuterRef("data"))
        ano_do_item = matriculas.filter(turma__ano_letivo_id=OuterRef("bimestre__ano_letivo_id"))
        original_visivel = matriculas_da_turma.vigentes_em(data=OuterRef("reposicao_de__data"))
        reposicao_visivel = matriculas_da_turma.vigentes_em(data=OuterRef("reposicao__data"))
        return itens.filter(Exists(turma_do_item) | (Q(turma__isnull=True) & Exists(ano_do_item))).annotate(
            data_original=Case(When(Exists(original_visivel), then=F("reposicao_de__data"))),
            reposicao_em=Case(When(Exists(reposicao_visivel), then=F("reposicao__data"))),
        )
    if usuario.perfil == Usuario.Perfil.PROFESSOR:
        vinculos = VinculoDocente.objects.filter(professor=usuario)
        turma_do_item = vinculos.filter(turma_id=OuterRef("turma_id"))
        ano_do_item = vinculos.filter(turma__ano_letivo_id=OuterRef("bimestre__ano_letivo_id"))
        return itens.filter(Exists(turma_do_item) | (Q(turma__isnull=True) & Exists(ano_do_item)))
    if usuario.perfil in (Usuario.Perfil.COORDENACAO, Usuario.Perfil.DIRETORIA):
        return itens
    return itens.none()


def opcoes_de_cadastro() -> dict:
    return {
        "bimestres": Bimestre.objects.select_related("ano_letivo"),
        "turmas": Turma.objects.select_related("ano_letivo"),
        "disciplinas": Disciplina.objects.all(),
    }
