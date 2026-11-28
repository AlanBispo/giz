from datetime import date

from django.db.models import Exists, OuterRef, QuerySet, Subquery, TextField, Value
from django.db.models.functions import Coalesce

from atividades.selectors import vinculos_do_professor
from calendario.models import ItemCalendario
from contas.models import Usuario
from frequencia.models import Frequencia


def aulas_do_professor(*, professor: Usuario) -> QuerySet[ItemCalendario]:
    vinculos = vinculos_do_professor(professor=professor).filter(
        turma_id=OuterRef("turma_id"), disciplina_id=OuterRef("disciplina_id"),
    )
    return ItemCalendario.objects.filter(tipo=ItemCalendario.Tipo.AULA).annotate(
        vinculo=Subquery(vinculos.values("pk")[:1]),
    ).filter(Exists(vinculos))


def aulas_do_diario(*, usuario: Usuario) -> QuerySet[ItemCalendario]:
    aulas = ItemCalendario.objects.filter(tipo=ItemCalendario.Tipo.AULA)
    if usuario.perfil == Usuario.Perfil.PROFESSOR:
        aulas = aulas_do_professor(professor=usuario)
    elif usuario.perfil not in (Usuario.Perfil.COORDENACAO, Usuario.Perfil.DIRETORIA):
        return aulas.none()

    marcacoes = Frequencia.objects.filter(
        chamada__turma_id=OuterRef("turma_id"),
        chamada__disciplina_id=OuterRef("disciplina_id"),
        chamada__data=OuterRef("data"),
    )
    return aulas.select_related("turma__ano_letivo", "disciplina").annotate(
        conteudo=Coalesce("registro_diario__conteudo", Value(""), output_field=TextField()),
        versao=Coalesce("registro_diario__versao", Value(0)),
        tem_chamada=Exists(marcacoes), tem_faltas=Exists(marcacoes.filter(presente=False)),
    ).order_by("-data", "turma__nome", "disciplina__nome", "pk")


def opcoes_do_diario(*, aulas: QuerySet[ItemCalendario]) -> list[dict]:
    return list(aulas.values(
        "turma_id", "turma__nome", "turma__ano_letivo__ano", "disciplina_id", "disciplina__nome",
    ).order_by("turma__ano_letivo__ano", "turma__nome", "disciplina__nome").distinct())


def filtrar_aulas(
    *, aulas: QuerySet[ItemCalendario], turma: int | None = None, disciplina: int | None = None,
    de: date | None = None, ate: date | None = None,
) -> QuerySet[ItemCalendario]:
    filtros = {"turma_id": turma, "disciplina_id": disciplina, "data__gte": de, "data__lte": ate}
    return aulas.filter(**{campo: valor for campo, valor in filtros.items() if valor is not None})
