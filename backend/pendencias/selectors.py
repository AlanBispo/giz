from datetime import date, timedelta

from django.db.models import (
    Case, Count, Exists, F, IntegerField, OuterRef, Q, QuerySet, Subquery, When,
)
from django.db.models.functions import Coalesce, Greatest

from atividades.models import Entrega, Publicacao
from calendario.models import ItemCalendario
from escolas.models import Escola, Matricula, VinculoDocente
from frequencia.models import Frequencia
from notas.models import Nota


def _contagem(consulta: QuerySet, *, grupo: str) -> Coalesce:
    total = consulta.order_by().values(grupo).annotate(total=Count("pk")).values("total")
    return Coalesce(Subquery(total, output_field=IntegerField()), 0)


def _professores(*, pares: set[tuple[int, int]]) -> dict[tuple[int, int], list[str]]:
    nomes: dict[tuple[int, int], list[str]] = {}
    turmas = {turma for turma, _ in pares}
    vinculos = VinculoDocente.objects.filter(turma_id__in=turmas).select_related("professor").order_by(
        "professor__first_name", "professor__last_name", "pk",
    )
    for vinculo in vinculos:
        chave = (vinculo.turma_id, vinculo.disciplina_id)
        if chave in pares:
            nomes.setdefault(chave, []).append(vinculo.professor.nome_de_exibicao)
    return nomes


def _filtrar(
    consulta: QuerySet, *, turma: int | None, disciplina: int | None, professor: int | None,
    de: date | None, ate: date | None,
) -> QuerySet:
    filtros = {"turma_id": turma, "disciplina_id": disciplina, "data__gte": de, "data__lte": ate}
    consulta = consulta.filter(**{campo: valor for campo, valor in filtros.items() if valor is not None})
    if professor is not None:
        consulta = consulta.filter(Exists(VinculoDocente.objects.filter(
            professor_id=professor, turma_id=OuterRef("turma_id"), disciplina_id=OuterRef("disciplina_id"),
        )))
    return consulta


def anotacoes_de_chamada() -> dict[str, Coalesce]:
    esperadas = Matricula.objects.filter(turma_id=OuterRef("turma_id")).vigentes_em(data=OuterRef("data"))
    registradas = Frequencia.objects.filter(
        chamada__turma_id=OuterRef("turma_id"), chamada__disciplina_id=OuterRef("disciplina_id"),
        chamada__data=OuterRef("data"),
    ).filter(
        Q(matricula__inicio__isnull=True) | Q(matricula__inicio__lte=OuterRef("data")),
        Q(matricula__fim__isnull=True) | Q(matricula__fim__gt=OuterRef("data")),
    )
    return {
        "esperadas": _contagem(esperadas, grupo="turma_id"),
        "registradas": _contagem(registradas, grupo="chamada_id"),
        "presencas": _contagem(registradas.filter(presente=True), grupo="chamada_id"),
    }


def anotacoes_de_lancamento() -> dict[str, Coalesce | Case]:
    publicacao = OuterRef(OuterRef("pk"))
    sem_nota = ~Exists(Nota.objects.filter(publicacao_id=publicacao, matricula__aluno_id=OuterRef("aluno_id")))
    vigentes = Matricula.objects.filter(turma_id=OuterRef("turma_id")).para_publicacao(data=OuterRef("publicada_em"))
    com_entrega = Matricula.objects.filter(
        Exists(Entrega.objects.filter(publicacao_id=publicacao, matricula_id=OuterRef("pk"))),
        turma_id=OuterRef("turma_id"),
    )
    return {
        "lancadas": _contagem(Nota.objects.filter(publicacao_id=OuterRef("pk")), grupo="publicacao_id"),
        "pendentes": Case(
            When(prazo_entrega__isnull=True, then=_contagem(vigentes.filter(sem_nota), grupo="turma_id")),
            default=_contagem(com_entrega.filter(sem_nota), grupo="turma_id"),
        ),
    }


def chamadas_pendentes(*, hoje: date, **filtros: int | date | None) -> list[dict]:
    aulas = list(
        _filtrar(
            ItemCalendario.objects.filter(tipo=ItemCalendario.Tipo.AULA, cancelada=False, data__lt=hoje),
            **filtros,
        )
        .select_related("turma__ano_letivo", "disciplina", "reposicao_de")
        .annotate(**anotacoes_de_chamada())
        .filter(registradas__lt=F("esperadas"))
        .order_by("data", "turma__nome", "disciplina__nome", "pk")
    )
    professores = _professores(pares={(a.turma_id, a.disciplina_id) for a in aulas})
    return [
        {
            "aula_id": aula.pk,
            "data": aula.data,
            "reposicao_de": aula.reposicao_de.data if aula.reposicao_de else None,
            "turma_id": aula.turma_id,
            "turma": str(aula.turma),
            "disciplina_id": aula.disciplina_id,
            "disciplina": aula.disciplina.nome,
            "professores": professores.get((aula.turma_id, aula.disciplina_id), []),
            "esperadas": aula.esperadas,
            "registradas": aula.registradas,
            "situacao": "ausente" if aula.registradas == 0 else "incompleta",
        }
        for aula in aulas
    ]


def notas_atrasadas(*, hoje: date, dias: int, **filtros: int | date | None) -> list[dict]:
    publicacoes = list(
        _filtrar(Publicacao.objects.all(), **filtros)
        .annotate(inicio_do_prazo=Greatest("data", "publicada_em"), **anotacoes_de_lancamento())
        .filter(inicio_do_prazo__lt=hoje - timedelta(days=dias), pendentes__gt=0)
        .select_related("turma__ano_letivo", "disciplina", "bimestre")
        .order_by("data", "turma__nome", "disciplina__nome", "pk")
    )
    professores = _professores(pares={(p.turma_id, p.disciplina_id) for p in publicacoes})
    return [
        {
            "publicacao_id": item.pk,
            "titulo": item.titulo,
            "tipo": item.tipo,
            "data": item.data,
            "prazo_lancamento": item.inicio_do_prazo + timedelta(days=dias),
            "bimestre": item.bimestre.numero,
            "turma_id": item.turma_id,
            "turma": str(item.turma),
            "disciplina_id": item.disciplina_id,
            "disciplina": item.disciplina.nome,
            "professores": professores.get((item.turma_id, item.disciplina_id), []),
            "esperadas": item.lancadas + item.pendentes,
            "lancadas": item.lancadas,
        }
        for item in publicacoes
    ]


def painel(*, hoje: date, filtros: dict) -> dict:
    dias = Escola.objects.get().dias_lancamento_notas
    campos = {campo: filtros.get(campo) for campo in ("turma", "disciplina", "professor", "de", "ate")}
    if campos["de"] is None and campos["ate"] is None:
        campos["de"] = date(hoje.year, 1, 1)
    return {
        "hoje": hoje,
        "de": campos["de"],
        "dias_lancamento_notas": dias,
        "chamadas": chamadas_pendentes(hoje=hoje, **campos),
        "notas": notas_atrasadas(hoje=hoje, dias=dias, **campos),
    }
