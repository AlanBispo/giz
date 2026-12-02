from datetime import date
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal

from django.db.models import DecimalField, OuterRef, QuerySet, Subquery, Sum, Value
from django.db.models.functions import Coalesce

from atividades.models import Publicacao
from calendario.models import ItemCalendario
from escolas.models import Bimestre, Turma
from fechamento.selectors import disciplinas_das_turmas
from notas.models import Nota
from pendencias.selectors import anotacoes_de_chamada, anotacoes_de_lancamento, contagem, marcacoes_vigentes


def _percentual(parte: Decimal | int, todo: Decimal | int, *, arredondamento: str = ROUND_HALF_UP) -> Decimal | None:
    if not todo:
        return None
    return (Decimal(parte) * 100 / Decimal(todo)).quantize(Decimal("0.1"), rounding=arredondamento)


def _cobertura(parte: int, todo: int) -> Decimal | None:
    return _percentual(parte, todo, arredondamento=ROUND_DOWN)


def _situacao(*, registrados: int, esperados: int) -> str:
    if registrados == 0:
        return "sem_dados"
    return "parcial" if registrados < esperados else "completo"


def _publicacoes(*, turma: Turma, bimestre: Bimestre | None, hoje: date) -> QuerySet[Publicacao]:
    pontos = Nota.objects.filter(publicacao_id=OuterRef("pk")).order_by().values("publicacao_id").annotate(
        total=Sum("valor"),
    ).values("total")
    publicacoes = Publicacao.objects.filter(turma=turma, data__lt=hoje).select_related("disciplina")
    if bimestre is not None:
        publicacoes = publicacoes.filter(bimestre=bimestre)
    return publicacoes.annotate(
        pontos=Coalesce(Subquery(pontos, output_field=DecimalField()), Value(Decimal("0"))),
        **anotacoes_de_lancamento(),
    )


def _aulas(*, turma: Turma, bimestre: Bimestre | None, hoje: date) -> QuerySet[ItemCalendario]:
    aulas = ItemCalendario.objects.filter(tipo=ItemCalendario.Tipo.AULA, turma=turma, cancelada=False, data__lt=hoje)
    if bimestre is not None:
        aulas = aulas.filter(bimestre=bimestre)
    return aulas.select_related("disciplina").annotate(
        presencas=contagem(marcacoes_vigentes().filter(presente=True), grupo="chamada_id"), **anotacoes_de_chamada(),
    ).filter(esperadas__gt=0)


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
            "cobertura": _cobertura(totais["lancadas"], totais["esperadas_notas"]),
            "pontos_obtidos": totais["pontos_obtidos"],
            "pontos_possiveis": totais["pontos_possiveis"],
            "aproveitamento": _percentual(totais["pontos_obtidos"], totais["pontos_possiveis"]),
            "situacao": _situacao(registrados=totais["lancadas"], esperados=totais["esperadas_notas"]),
        },
        "frequencia": {
            "aulas": totais["aulas"],
            "marcacoes_registradas": totais["registradas"],
            "marcacoes_esperadas": totais["esperadas_marcacoes"],
            "cobertura": _cobertura(totais["registradas"], totais["esperadas_marcacoes"]),
            "presencas": totais["presencas"],
            "faltas": totais["registradas"] - totais["presencas"],
            "taxa_presenca": _percentual(totais["presencas"], totais["registradas"]),
            "situacao": _situacao(registrados=totais["registradas"], esperados=totais["esperadas_marcacoes"]),
        },
    }


def indicadores_da_turma(*, turma: Turma, bimestre: Bimestre | None, hoje: date) -> dict:
    nomes = {d.pk: d.nome for d in disciplinas_das_turmas(turmas=[turma])}
    totais = {pk: _vazio() for pk in nomes}
    for publicacao in _publicacoes(turma=turma, bimestre=bimestre, hoje=hoje):
        nomes.setdefault(publicacao.disciplina_id, publicacao.disciplina.nome)
        item = totais.setdefault(publicacao.disciplina_id, _vazio())
        item["lancadas"] += publicacao.lancadas
        item["esperadas_notas"] += publicacao.lancadas + publicacao.pendentes
        item["pontos_obtidos"] += publicacao.pontos
        item["pontos_possiveis"] += publicacao.valor * publicacao.lancadas
    for aula in _aulas(turma=turma, bimestre=bimestre, hoje=hoje):
        nomes.setdefault(aula.disciplina_id, aula.disciplina.nome)
        item = totais.setdefault(aula.disciplina_id, _vazio())
        item["aulas"] += 1
        item["registradas"] += aula.registradas
        item["esperadas_marcacoes"] += aula.esperadas
        item["presencas"] += aula.presencas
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
