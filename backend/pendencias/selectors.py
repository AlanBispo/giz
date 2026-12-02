from datetime import date, timedelta

from django.db.models import Count, Exists, F, Func, IntegerField, OuterRef, Q, QuerySet, Subquery
from django.db.models.functions import Coalesce

from atividades.models import Publicacao
from calendario.models import ItemCalendario
from escolas.models import Escola, Matricula, VinculoDocente
from frequencia.models import Frequencia
from notas.selectors import matriculas_para_lancamento


def _contagem(consulta: QuerySet) -> Coalesce:
    total = consulta.order_by().annotate(total=Func(F("pk"), function="COUNT")).values("total")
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


def chamadas_pendentes(*, hoje: date, **filtros: int | date | None) -> list[dict]:
    esperadas = Matricula.objects.filter(turma_id=OuterRef("turma_id")).vigentes_em(data=OuterRef("data"))
    registradas = Frequencia.objects.filter(
        chamada__turma_id=OuterRef("turma_id"), chamada__disciplina_id=OuterRef("disciplina_id"),
        chamada__data=OuterRef("data"),
    ).filter(
        Q(matricula__inicio__isnull=True) | Q(matricula__inicio__lte=OuterRef("data")),
        Q(matricula__fim__isnull=True) | Q(matricula__fim__gt=OuterRef("data")),
    )
    aulas = _filtrar(
        ItemCalendario.objects.filter(tipo=ItemCalendario.Tipo.AULA, cancelada=False, data__lt=hoje),
        **filtros,
    ).select_related("turma__ano_letivo", "disciplina", "reposicao_de").annotate(
        esperadas=_contagem(esperadas), registradas=_contagem(registradas),
    ).filter(registradas__lt=F("esperadas")).order_by(
        "data", "turma__nome", "disciplina__nome", "pk",
    )
    aulas = list(aulas)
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
        _filtrar(Publicacao.objects.filter(data__lt=hoje - timedelta(days=dias)), **filtros)
        .select_related("turma__ano_letivo", "disciplina", "bimestre")
        .order_by("data", "turma__nome", "disciplina__nome", "pk")
    )
    pendencias = []
    for publicacao in publicacoes:
        totais = matriculas_para_lancamento(publicacao=publicacao).aggregate(
            esperadas=Count("pk"), pendentes=Count("pk", filter=Q(tem_nota=False)),
        )
        if totais["pendentes"]:
            pendencias.append((publicacao, totais))
    professores = _professores(pares={(p.turma_id, p.disciplina_id) for p, _ in pendencias})
    return [
        {
            "publicacao_id": publicacao.pk,
            "titulo": publicacao.titulo,
            "tipo": publicacao.tipo,
            "data": publicacao.data,
            "prazo_lancamento": publicacao.data + timedelta(days=dias),
            "bimestre": publicacao.bimestre.numero,
            "turma_id": publicacao.turma_id,
            "turma": str(publicacao.turma),
            "disciplina_id": publicacao.disciplina_id,
            "disciplina": publicacao.disciplina.nome,
            "professores": professores.get((publicacao.turma_id, publicacao.disciplina_id), []),
            "esperadas": totais["esperadas"],
            "lancadas": totais["esperadas"] - totais["pendentes"],
        }
        for publicacao, totais in pendencias
    ]


def painel(*, hoje: date, filtros: dict) -> dict:
    dias = Escola.objects.get().dias_lancamento_notas
    campos = {campo: filtros.get(campo) for campo in ("turma", "disciplina", "professor", "de", "ate")}
    return {
        "hoje": hoje,
        "dias_lancamento_notas": dias,
        "chamadas": chamadas_pendentes(hoje=hoje, **campos),
        "notas": notas_atrasadas(hoje=hoje, dias=dias, **campos),
    }
