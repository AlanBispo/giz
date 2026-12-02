from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from django.db.models import (
    Case, Count, DecimalField, Exists, IntegerField, OuterRef, Q, QuerySet, Subquery, Sum, Value, When,
)
from django.db.models.functions import Coalesce

from atividades.models import Entrega, Publicacao
from calendario.models import ItemCalendario
from escolas.models import Bimestre, Disciplina, Matricula, Turma
from fechamento.selectors import disciplinas_das_turmas
from frequencia.models import Frequencia
from notas.models import Nota


def _contagem(consulta: QuerySet, *, grupo: str) -> Coalesce:
    total = consulta.order_by().values(grupo).annotate(total=Count("pk")).values("total")
    return Coalesce(Subquery(total, output_field=IntegerField()), 0)


def _percentual(parte: Decimal | int, todo: Decimal | int) -> Decimal | None:
    if not todo:
        return None
    return (Decimal(parte) * 100 / Decimal(todo)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def _situacao(*, registrados: int, esperados: int) -> str:
    if registrados == 0:
        return "sem_dados"
    return "parcial" if registrados < esperados else "completo"


def _publicacoes(*, turma: Turma, bimestre: Bimestre | None, hoje: date) -> QuerySet[Publicacao]:
    publicacao = OuterRef(OuterRef("pk"))
    sem_nota = ~Exists(Nota.objects.filter(publicacao_id=publicacao, matricula__aluno_id=OuterRef("aluno_id")))
    vigentes = Matricula.objects.filter(turma_id=OuterRef("turma_id")).para_publicacao(data=OuterRef("publicada_em"))
    com_entrega = Matricula.objects.filter(
        Exists(Entrega.objects.filter(publicacao_id=publicacao, matricula_id=OuterRef("pk"))),
        turma_id=OuterRef("turma_id"),
    )
    notas = Nota.objects.filter(publicacao_id=OuterRef("pk"))
    pontos = notas.order_by().values("publicacao_id").annotate(total=Sum("valor")).values("total")
    publicacoes = Publicacao.objects.filter(turma=turma, data__lt=hoje)
    if bimestre is not None:
        publicacoes = publicacoes.filter(bimestre=bimestre)
    return publicacoes.annotate(
        lancadas=_contagem(notas, grupo="publicacao_id"),
        pontos=Coalesce(Subquery(pontos, output_field=DecimalField()), Value(Decimal("0"))),
        pendentes=Case(
            When(prazo_entrega__isnull=True, then=_contagem(vigentes.filter(sem_nota), grupo="turma_id")),
            default=_contagem(com_entrega.filter(sem_nota), grupo="turma_id"),
        ),
    )


def _aulas(*, turma: Turma, bimestre: Bimestre | None, hoje: date) -> QuerySet[ItemCalendario]:
    esperadas = Matricula.objects.filter(turma_id=OuterRef("turma_id")).vigentes_em(data=OuterRef("data"))
    marcacoes = Frequencia.objects.filter(
        chamada__turma_id=OuterRef("turma_id"), chamada__disciplina_id=OuterRef("disciplina_id"),
        chamada__data=OuterRef("data"),
    ).filter(
        Q(matricula__inicio__isnull=True) | Q(matricula__inicio__lte=OuterRef("data")),
        Q(matricula__fim__isnull=True) | Q(matricula__fim__gt=OuterRef("data")),
    )
    aulas = ItemCalendario.objects.filter(tipo=ItemCalendario.Tipo.AULA, turma=turma, cancelada=False, data__lt=hoje)
    if bimestre is not None:
        aulas = aulas.filter(bimestre=bimestre)
    return aulas.annotate(
        esperadas=_contagem(esperadas, grupo="turma_id"),
        registradas=_contagem(marcacoes, grupo="chamada_id"),
        presencas=_contagem(marcacoes.filter(presente=True), grupo="chamada_id"),
    )


def _vazio() -> dict:
    return {
        "lancadas": 0, "esperadas_notas": 0, "pontos_obtidos": Decimal("0"), "pontos_possiveis": Decimal("0"),
        "aulas": 0, "registradas": 0, "esperadas_marcacoes": 0, "presencas": 0,
    }


def _indicadores(totais: dict) -> dict:
    return {
        "desempenho": {
            "notas_lancadas": totais["lancadas"],
            "notas_esperadas": totais["esperadas_notas"],
            "cobertura": _percentual(totais["lancadas"], totais["esperadas_notas"]),
            "pontos_obtidos": totais["pontos_obtidos"],
            "pontos_possiveis": totais["pontos_possiveis"],
            "aproveitamento": _percentual(totais["pontos_obtidos"], totais["pontos_possiveis"]),
            "situacao": _situacao(registrados=totais["lancadas"], esperados=totais["esperadas_notas"]),
        },
        "frequencia": {
            "aulas": totais["aulas"],
            "marcacoes_registradas": totais["registradas"],
            "marcacoes_esperadas": totais["esperadas_marcacoes"],
            "cobertura": _percentual(totais["registradas"], totais["esperadas_marcacoes"]),
            "presencas": totais["presencas"],
            "faltas": totais["registradas"] - totais["presencas"],
            "taxa_presenca": _percentual(totais["presencas"], totais["registradas"]),
            "situacao": _situacao(registrados=totais["registradas"], esperados=totais["esperadas_marcacoes"]),
        },
    }


def indicadores_da_turma(*, turma: Turma, bimestre: Bimestre | None, hoje: date) -> dict:
    disciplinas: list[Disciplina] = list(disciplinas_das_turmas(turmas=[turma]))
    totais = {d.pk: _vazio() for d in disciplinas}
    for publicacao in _publicacoes(turma=turma, bimestre=bimestre, hoje=hoje):
        item = totais[publicacao.disciplina_id]
        item["lancadas"] += publicacao.lancadas
        item["esperadas_notas"] += publicacao.lancadas + publicacao.pendentes
        item["pontos_obtidos"] += publicacao.pontos
        item["pontos_possiveis"] += publicacao.valor * publicacao.lancadas
    for aula in _aulas(turma=turma, bimestre=bimestre, hoje=hoje):
        item = totais.setdefault(aula.disciplina_id, _vazio())
        if aula.esperadas == 0 and aula.registradas == 0:
            continue
        item["aulas"] += 1
        item["registradas"] += aula.registradas
        item["esperadas_marcacoes"] += aula.esperadas
        item["presencas"] += aula.presencas
    nomes = {d.pk: d.nome for d in Disciplina.objects.filter(pk__in=totais)}
    geral = _vazio()
    for item in totais.values():
        for campo, valor in item.items():
            geral[campo] += valor
    return {
        "turma": turma.nome,
        "ano": turma.ano_letivo.ano,
        "bimestre": bimestre.numero if bimestre else None,
        "hoje": hoje,
        "disciplinas": [
            {"disciplina_id": pk, "disciplina": nomes[pk], **_indicadores(item)}
            for pk, item in sorted(totais.items(), key=lambda par: (nomes[par[0]], par[0]))
        ],
        "turma_toda": _indicadores(geral),
    }
