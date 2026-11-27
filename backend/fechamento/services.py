from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import ValidationError
from django.db import transaction

from boletim.selectors import alunos_da_turma
from contas.models import Usuario
from escolas.models import AnoLetivo, Disciplina, Escola, Turma, VinculoDocente

from . import selectors
from .models import Fechamento, Recuperacao, Resultado

PENDENTE = "pendente"
FREQUENCIA_MINIMA = Decimal("75")
DESCRICAO_DA_REGRA = (
    "Média simples das notas bimestrais, arredondada para uma casa decimal (0,05 sobe). "
    "Recuperação para média abaixo da mínima: (média anual + recuperação) / 2, sem reduzir a média. "
    "Frequência abaixo de 75% das chamadas registradas no ano reprova."
)


@dataclass
class Apuracao:
    aluno: Usuario
    disciplina: Disciplina
    ano_letivo: AnoLetivo
    notas: list[dict] = field(default_factory=list)
    pendencias: list[str] = field(default_factory=list)
    media_anual: Decimal | None = None
    recuperacao: Decimal | None = None
    nota_final: Decimal | None = None
    frequencia: Decimal | None = None
    resultado: str = PENDENTE
    recuperavel: bool = False
    fechamento: Fechamento | None = None


def _arredondar(valor: Decimal) -> Decimal:
    return valor.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def calcular_resultado(
    *, notas: dict[int, Decimal | None], conflitos: set[int], recuperacao: Decimal | None,
    presencas: tuple[int, int] | None, media_minima: Decimal,
) -> dict:
    frequencia = Decimal(presencas[0] * 100) / Decimal(presencas[1]) if presencas and presencas[1] else None
    apurado = {
        "frequencia": None if frequencia is None else _arredondar(frequencia), "pendencias": [],
        "media_anual": None, "recuperacao": None, "nota_final": None, "resultado": PENDENTE, "recuperavel": False,
    }
    if not notas:
        return {**apurado, "pendencias": ["Cadastre os bimestres do ano letivo."]}
    pendencias = [f"Notas em mais de uma turma no {numero}º bimestre." for numero in sorted(conflitos)]
    pendencias += [
        f"Sem nota no {numero}º bimestre." for numero, nota in notas.items() if nota is None and numero not in conflitos
    ]
    if pendencias:
        return {**apurado, "pendencias": pendencias}

    media = _arredondar(sum(notas.values()) / len(notas))
    reprovado_por_frequencia = frequencia is not None and frequencia < FREQUENCIA_MINIMA
    abaixo_da_media = media < media_minima
    apurado.update(media_anual=media, nota_final=media, recuperavel=abaixo_da_media and not reprovado_por_frequencia)
    if reprovado_por_frequencia:
        return {**apurado, "resultado": Resultado.REPROVADO_FREQUENCIA}
    if not abaixo_da_media:
        return {**apurado, "resultado": Resultado.APROVADO}
    if recuperacao is None:
        return {**apurado, "nota_final": None, "pendencias": ["Aguardando a recuperação."]}
    final = max(media, _arredondar((media + recuperacao) / 2))
    resultado = Resultado.APROVADO_RECUPERACAO if final >= media_minima else Resultado.REPROVADO
    return {**apurado, "recuperacao": recuperacao, "nota_final": final, "resultado": resultado}


def _de_fechamento(item: Apuracao, fechamento: Fechamento) -> Apuracao:
    item.fechamento = fechamento
    item.notas = [{"bimestre": int(numero), "nota": Decimal(nota)} for numero, nota in fechamento.notas.items()]
    item.media_anual, item.recuperacao = fechamento.media_anual, fechamento.recuperacao
    item.nota_final, item.frequencia, item.resultado = fechamento.nota_final, fechamento.frequencia, fechamento.resultado
    return item


def apurar(*, pares: list[tuple[Usuario, Disciplina, AnoLetivo]]) -> list[Apuracao]:
    media_minima = Escola.objects.get().media_minima
    itens = []
    for ano_letivo in {ano for _, _, ano in pares}:
        alunos = list({aluno.pk for aluno, _, ano in pares if ano == ano_letivo})
        bimestres = selectors.numeros_dos_bimestres(ano_letivo=ano_letivo)
        notas = selectors.notas_por_bimestre(ano_letivo=ano_letivo, alunos=alunos)
        presencas = selectors.presencas(ano_letivo=ano_letivo, alunos=alunos)
        recuperacoes = selectors.recuperacoes(ano_letivo=ano_letivo, alunos=alunos)
        fechamentos = selectors.fechamentos(ano_letivo=ano_letivo, alunos=alunos)
        for aluno, disciplina, ano in pares:
            if ano != ano_letivo:
                continue
            item = Apuracao(aluno=aluno, disciplina=disciplina, ano_letivo=ano)
            fechamento = fechamentos.get((aluno.pk, disciplina.pk))
            if fechamento is not None:
                itens.append(_de_fechamento(item, fechamento))
                continue
            lancadas = {numero: notas.get((aluno.pk, disciplina.pk, numero)) for numero in bimestres}
            conflitos = {numero for numero, nota in lancadas.items() if nota is not None and nota.turmas > 1}
            do_aluno = {
                numero: None if nota is None or numero in conflitos else nota.total
                for numero, nota in lancadas.items()
            }
            item.notas = [{"bimestre": numero, "nota": nota} for numero, nota in do_aluno.items()]
            apurado = calcular_resultado(
                notas=do_aluno, conflitos=conflitos, recuperacao=recuperacoes.get((aluno.pk, disciplina.pk)),
                presencas=presencas.get(aluno.pk), media_minima=media_minima,
            )
            item.pendencias, item.resultado = apurado["pendencias"], apurado["resultado"]
            item.media_anual, item.nota_final = apurado["media_anual"], apurado["nota_final"]
            item.recuperacao, item.recuperavel = apurado["recuperacao"], apurado["recuperavel"]
            item.frequencia = apurado["frequencia"]
            itens.append(item)
    return sorted(
        itens, key=lambda i: (-i.ano_letivo.ano, i.aluno.first_name, i.aluno.last_name, i.aluno.pk, i.disciplina.nome),
    )


def apuracao_da_turma(
    *, turma: Turma, disciplinas: list[Disciplina] | None = None, somente_atuais: bool = False,
) -> list[Apuracao]:
    if disciplinas is None:
        disciplinas = list(selectors.disciplinas_das_turmas(turmas=[turma]))
    alunos = selectors.alunos_atuais_da_turma(turma=turma) if somente_atuais else alunos_da_turma(turma=turma)
    return apurar(pares=[(aluno, disciplina, turma.ano_letivo) for aluno in alunos for disciplina in disciplinas])


def apuracao_do_aluno(*, aluno: Usuario) -> list[Apuracao]:
    turmas_por_ano: dict[AnoLetivo, list[Turma]] = {}
    for matricula in selectors.matriculas_do_aluno(aluno=aluno):
        turmas_por_ano.setdefault(matricula.turma.ano_letivo, []).append(matricula.turma)
    return apurar(pares=[
        (aluno, disciplina, ano)
        for ano, turmas in turmas_por_ano.items()
        for disciplina in selectors.disciplinas_das_turmas(turmas=turmas)
    ])


def vinculo_do_professor(*, professor: Usuario, vinculo_id: int) -> VinculoDocente:
    return VinculoDocente.objects.select_related("turma__ano_letivo", "disciplina").get(
        professor=professor, pk=vinculo_id,
    )


@transaction.atomic
def registrar_recuperacao(
    *, professor: Usuario, vinculo_id: int, aluno_id: int, nota: Decimal,
) -> Apuracao:
    escola = Escola.objects.select_for_update().get()
    vinculo = vinculo_do_professor(professor=professor, vinculo_id=vinculo_id)
    aluno = selectors.alunos_atuais_da_turma(turma=vinculo.turma).get(pk=aluno_id)
    item = apurar(pares=[(aluno, vinculo.disciplina, vinculo.turma.ano_letivo)])[0]
    if item.fechamento is not None:
        raise ValidationError({"nota": "O resultado desta disciplina já foi fechado."})
    if item.media_anual is None:
        raise ValidationError({"nota": "Resolva as pendências de notas dos bimestres antes da recuperação."})
    if not item.recuperavel:
        raise ValidationError({"nota": "A recuperação é só para alunos abaixo da média e com frequência suficiente."})
    maximo = escola.pontos_atividades + escola.pontos_prova
    if not Decimal("0") <= nota <= maximo:
        raise ValidationError({"nota": f"Informe uma nota entre 0 e {str(maximo).replace('.', ',')}."})

    Recuperacao.objects.update_or_create(
        aluno=aluno, ano_letivo=vinculo.turma.ano_letivo, disciplina=vinculo.disciplina,
        defaults={"nota": nota, "registrada_por": professor},
    )
    return apurar(pares=[(aluno, vinculo.disciplina, vinculo.turma.ano_letivo)])[0]


@transaction.atomic
def fechar_turma(*, diretoria: Usuario, turma: Turma) -> list[Apuracao]:
    escola = Escola.objects.select_for_update().get()
    regra = {
        "descricao": DESCRICAO_DA_REGRA,
        "media_minima": str(escola.media_minima),
        "frequencia_minima": str(FREQUENCIA_MINIMA),
    }
    for item in apuracao_da_turma(turma=turma):
        if item.fechamento is not None or item.pendencias:
            continue
        Fechamento.objects.create(
            aluno=item.aluno, ano_letivo=item.ano_letivo, disciplina=item.disciplina,
            notas={str(n["bimestre"]): str(n["nota"]) for n in item.notas},
            media_anual=item.media_anual, recuperacao=item.recuperacao, nota_final=item.nota_final,
            frequencia=item.frequencia, regra=regra, resultado=item.resultado, fechado_por=diretoria,
        )
    return apuracao_da_turma(turma=turma)
