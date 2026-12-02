import unicodedata
from datetime import date

from contas.models import Usuario
from escolas.models import AnoLetivo, Escola, Matricula, Turma
from fechamento import selectors as fechamento_selectors
from fechamento.models import Resultado
from fechamento.services import Apuracao, apurar

from . import selectors

OBSERVACAO_HISTORICO = "Constam apenas os anos letivos cursados no Giz."


class AlunoSemMatricula(Exception):
    pass


def _ordem_alfabetica(nome: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode()
    return sem_acento.casefold()


def _destino(matricula: Matricula) -> Matricula | None:
    try:
        return matricula.transferida_para
    except Matricula.DoesNotExist:
        return None


def _descrever_matricula(matricula: Matricula, *, turma_seguinte: str | None = None) -> dict:
    destino = _destino(matricula)
    return {
        "turma": matricula.turma.nome,
        "inicio": matricula.inicio,
        "fim": matricula.fim,
        "transferido_de": matricula.transferida_de.turma.nome if matricula.transferida_de else None,
        "transferido_para": destino.turma.nome if destino else turma_seguinte,
    }


def _final(matriculas: list[Matricula]) -> Matricula:
    abertas = [m for m in matriculas if m.fim is None]
    if abertas:
        return abertas[-1]
    return max(matriculas, key=lambda m: (m.fim, m.pk))


def _cronologica(matriculas: list[Matricula]) -> list[Matricula]:
    return sorted(matriculas, key=lambda m: (m.inicio or m.fim or date.min, m.pk))


def _saida(matriculas: list[Matricula]) -> date | None:
    final = _final(matriculas)
    return final.fim if final.fim and _destino(final) is None else None


def resultado_geral(*, resultados: list[str | None]) -> str | None:
    if not resultados or None in resultados:
        return None
    if Resultado.REPROVADO_FREQUENCIA in resultados:
        return Resultado.REPROVADO_FREQUENCIA
    if Resultado.REPROVADO in resultados:
        return Resultado.REPROVADO
    return Resultado.APROVADO


def _faltante(item: Apuracao) -> str:
    motivo = " ".join(item.pendencias) or "Aguardando o fechamento pela diretoria."
    return f"{item.ano_letivo.ano} · {item.disciplina.nome}: resultado não fechado. {motivo}"


def _ano_do_aluno(*, aluno: Usuario, ano_letivo: AnoLetivo, matriculas: list[Matricula]) -> dict:
    saida = _saida(matriculas)
    cursadas = [m.turma for m in matriculas if m.fim is None] or [_final(matriculas).turma]
    exigidas = {d.pk for d in fechamento_selectors.disciplinas_das_turmas(turmas=cursadas)}
    disciplinas = fechamento_selectors.disciplinas_das_turmas(turmas=[m.turma for m in matriculas])
    itens, faltantes = [], []
    for item in apurar(pares=[(aluno, disciplina, ano_letivo) for disciplina in disciplinas]):
        if item.fechamento is not None:
            itens.append(item)
        elif item.disciplina.pk in exigidas:
            itens.append(item)
            if saida is None:
                faltantes.append(_faltante(item))
    if not exigidas and saida is None:
        faltantes.append(f"{ano_letivo.ano} · Nenhuma disciplina vinculada à turma do aluno.")
    itens.sort(key=lambda item: (_ordem_alfabetica(item.disciplina.nome), item.disciplina.pk))
    fechados = [item.fechamento for item in itens if item.fechamento is not None]
    frequencia = max(fechados, key=lambda f: (f.fechado_em, f.pk)).frequencia if fechados else None
    resultado = None if saida or faltantes else resultado_geral(
        resultados=[item.resultado for item in itens],
    )
    return {
        "itens": itens, "faltantes": faltantes, "saida": saida, "frequencia": frequencia,
        "resultado_final": resultado, "matriculas": [_descrever_matricula(m) for m in _cronologica(matriculas)],
    }


def _identificacao(aluno: Usuario) -> tuple[dict, list[str]]:
    faltantes = [] if aluno.data_nascimento else ["Data de nascimento do aluno não cadastrada."]
    return {"id": aluno.pk, "nome": aluno.nome_de_exibicao, "data_nascimento": aluno.data_nascimento}, faltantes


def _fechado(item: Apuracao, campo: str):
    return getattr(item, campo) if item.fechamento is not None else None


def ficha_individual(*, aluno: Usuario, ano_letivo: AnoLetivo) -> dict:
    escola = Escola.objects.get()
    matriculas = selectors.matriculas_do_aluno(aluno=aluno, ano_letivo=ano_letivo)
    if not matriculas:
        raise AlunoSemMatricula
    identificacao, faltantes = _identificacao(aluno)
    ano = _ano_do_aluno(aluno=aluno, ano_letivo=ano_letivo, matriculas=matriculas)
    chamadas = selectors.chamadas_por_disciplina(aluno=aluno, ano_letivo=ano_letivo)
    disciplinas = []
    for item in ano["itens"]:
        registro = chamadas.get(item.disciplina.pk, {})
        disciplinas.append({
            "disciplina": item.disciplina.nome,
            "notas": item.notas if item.fechamento is not None else [],
            "media_anual": _fechado(item, "media_anual"),
            "recuperacao": _fechado(item, "recuperacao"),
            "nota_final": _fechado(item, "nota_final"),
            "aulas": registro.get("aulas"),
            "faltas": registro.get("faltas"),
            "resultado": _fechado(item, "resultado"),
        })
    return {
        "escola": escola.nome,
        "aluno": identificacao,
        "ano": ano_letivo.ano,
        "matriculas": ano["matriculas"],
        "saida": ano["saida"],
        "bimestres": fechamento_selectors.numeros_dos_bimestres(ano_letivo=ano_letivo),
        "disciplinas": disciplinas,
        "frequencia": ano["frequencia"],
        "resultado_final": ano["resultado_final"],
        "faltantes": faltantes + ano["faltantes"],
    }


def ata_de_resultados(*, turma: Turma) -> dict:
    escola = Escola.objects.get()
    disciplinas = sorted(
        fechamento_selectors.disciplinas_das_turmas(turmas=[turma]), key=lambda d: (_ordem_alfabetica(d.nome), d.pk),
    )
    em_outra_turma = selectors.turmas_abertas_no_ano(ano_letivo=turma.ano_letivo, exceto=turma)
    por_aluno: dict[int, list[Matricula]] = {}
    for matricula in selectors.matriculas_da_turma(turma=turma):
        por_aluno.setdefault(matricula.aluno_id, []).append(matricula)
    matriculas = sorted(
        (_final(lista) for lista in por_aluno.values()),
        key=lambda m: (_ordem_alfabetica(m.aluno.nome_de_exibicao), m.aluno.pk),
    )
    cursando = [m.aluno for m in matriculas if m.fim is None]
    apuracoes = {
        (item.aluno.pk, item.disciplina.pk): item
        for item in apurar(pares=[(a, d, turma.ano_letivo) for a in cursando for d in disciplinas])
    }
    alunos, faltantes = [], []
    for matricula in matriculas:
        resultados = []
        if matricula.fim is None:
            for disciplina in disciplinas:
                item = apuracoes[(matricula.aluno_id, disciplina.pk)]
                if item.fechamento is None:
                    faltantes.append(f"{matricula.aluno.nome_de_exibicao} · {_faltante(item)}")
                resultados.append({
                    "disciplina_id": disciplina.pk,
                    "nota_final": _fechado(item, "nota_final"),
                    "resultado": _fechado(item, "resultado"),
                })
        alunos.append({
            "id": matricula.aluno_id,
            "nome": matricula.aluno.nome_de_exibicao,
            "matricula": _descrever_matricula(
                matricula, turma_seguinte=em_outra_turma.get(matricula.aluno_id) if matricula.fim else None,
            ),
            "resultados": resultados,
            "resultado_final": resultado_geral(resultados=[r["resultado"] for r in resultados])
            if matricula.fim is None else None,
        })
    if not alunos:
        faltantes.append("Nenhum aluno matriculado na turma.")
    if cursando and not disciplinas:
        faltantes.append("Nenhuma disciplina vinculada à turma.")
    return {
        "escola": escola.nome,
        "turma": turma.nome,
        "ano": turma.ano_letivo.ano,
        "disciplinas": [{"id": d.pk, "nome": d.nome} for d in disciplinas],
        "alunos": alunos,
        "faltantes": faltantes,
    }


def historico_escolar(*, aluno: Usuario, de: int | None = None, ate: int | None = None) -> dict:
    escola = Escola.objects.get()
    identificacao, faltantes = _identificacao(aluno)
    por_ano: dict[AnoLetivo, list[Matricula]] = {}
    for matricula in selectors.matriculas_do_aluno(aluno=aluno):
        ano = matricula.turma.ano_letivo
        if (de is None or ano.ano >= de) and (ate is None or ano.ano <= ate):
            por_ano.setdefault(ano, []).append(matricula)
    anos = []
    for ano_letivo in sorted(por_ano, key=lambda a: a.ano):
        ano = _ano_do_aluno(aluno=aluno, ano_letivo=ano_letivo, matriculas=por_ano[ano_letivo])
        faltantes += ano["faltantes"]
        anos.append({
            "ano": ano_letivo.ano,
            "matriculas": ano["matriculas"],
            "saida": ano["saida"],
            "frequencia": ano["frequencia"],
            "disciplinas": [
                {
                    "disciplina": item.disciplina.nome,
                    "nota_final": _fechado(item, "nota_final"),
                    "resultado": _fechado(item, "resultado"),
                }
                for item in ano["itens"]
            ],
            "resultado_final": ano["resultado_final"],
        })
    if not anos:
        faltantes.append("Nenhum ano letivo cursado no Giz no período informado.")
    return {
        "escola": escola.nome,
        "aluno": identificacao,
        "anos": anos,
        "observacao": OBSERVACAO_HISTORICO,
        "faltantes": faltantes,
    }
