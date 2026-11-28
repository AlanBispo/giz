from datetime import date

from django.db.models import Count, Q

from contas.models import Usuario
from escolas.models import AnoLetivo, Escola, Matricula, Turma
from fechamento import selectors as fechamento_selectors
from fechamento.models import Resultado
from fechamento.services import Apuracao, apurar
from frequencia.models import Frequencia

OBSERVACAO_HISTORICO = "Constam apenas os anos letivos cursados no Giz."


def _matriculas(*, aluno: Usuario, ano_letivo: AnoLetivo | None = None) -> list[Matricula]:
    matriculas = Matricula.objects.filter(aluno=aluno).select_related(
        "turma__ano_letivo", "transferida_de__turma", "transferida_para__turma",
    )
    if ano_letivo is not None:
        matriculas = matriculas.filter(turma__ano_letivo=ano_letivo)
    return sorted(matriculas, key=lambda m: (m.turma.ano_letivo.ano, m.inicio or date.min, m.pk))


def _destino(matricula: Matricula) -> Matricula | None:
    try:
        return matricula.transferida_para
    except Matricula.DoesNotExist:
        return None


def _descrever_matricula(matricula: Matricula) -> dict:
    destino = _destino(matricula)
    return {
        "turma": matricula.turma.nome,
        "inicio": matricula.inicio,
        "fim": matricula.fim,
        "transferido_de": matricula.transferida_de.turma.nome if matricula.transferida_de else None,
        "transferido_para": destino.turma.nome if destino else None,
    }


def _saida(matriculas: list[Matricula]) -> date | None:
    ultima = matriculas[-1]
    return ultima.fim if ultima.fim and _destino(ultima) is None else None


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


def _apuracoes_do_ano(*, aluno: Usuario, ano_letivo: AnoLetivo, matriculas: list[Matricula]) -> list[Apuracao]:
    disciplinas = fechamento_selectors.disciplinas_das_turmas(turmas=[m.turma for m in matriculas])
    return apurar(pares=[(aluno, disciplina, ano_letivo) for disciplina in disciplinas])


def _identificacao(aluno: Usuario) -> tuple[dict, list[str]]:
    faltantes = [] if aluno.data_nascimento else ["Data de nascimento do aluno não cadastrada."]
    return {"id": aluno.pk, "nome": aluno.nome_de_exibicao, "data_nascimento": aluno.data_nascimento}, faltantes


def ficha_individual(*, aluno: Usuario, ano_letivo: AnoLetivo) -> dict:
    escola = Escola.objects.get()
    matriculas = _matriculas(aluno=aluno, ano_letivo=ano_letivo)
    if not matriculas:
        raise Matricula.DoesNotExist
    identificacao, faltantes = _identificacao(aluno)
    saida = _saida(matriculas)
    chamadas = {
        t["chamada__disciplina_id"]: t
        for t in Frequencia.objects.filter(matricula__aluno=aluno, chamada__turma__ano_letivo=ano_letivo)
        .values("chamada__disciplina_id").annotate(aulas=Count("pk"), faltas=Count("pk", filter=Q(presente=False)))
    }
    disciplinas, frequencia = [], None
    for item in _apuracoes_do_ano(aluno=aluno, ano_letivo=ano_letivo, matriculas=matriculas):
        fechado = item.fechamento is not None
        if not fechado and saida is None:
            faltantes.append(_faltante(item))
        if fechado:
            frequencia = item.frequencia
        registro = chamadas.get(item.disciplina.pk, {})
        disciplinas.append({
            "disciplina": item.disciplina.nome,
            "notas": item.notas if fechado else [],
            "media_anual": item.media_anual if fechado else None,
            "recuperacao": item.recuperacao if fechado else None,
            "nota_final": item.nota_final if fechado else None,
            "aulas": registro.get("aulas", 0),
            "faltas": registro.get("faltas", 0),
            "resultado": item.resultado if fechado else None,
            "fechado_em": item.fechamento.fechado_em if fechado else None,
        })
    return {
        "escola": escola.nome,
        "aluno": identificacao,
        "ano": ano_letivo.ano,
        "matriculas": [_descrever_matricula(m) for m in matriculas],
        "saida": saida,
        "bimestres": fechamento_selectors.numeros_dos_bimestres(ano_letivo=ano_letivo),
        "disciplinas": disciplinas,
        "frequencia": frequencia,
        "resultado_final": None if saida else resultado_geral(resultados=[d["resultado"] for d in disciplinas]),
        "faltantes": faltantes,
    }


def ata_de_resultados(*, turma: Turma) -> dict:
    escola = Escola.objects.get()
    disciplinas = list(fechamento_selectors.disciplinas_das_turmas(turmas=[turma]))
    matriculas: dict[int, Matricula] = {}
    for matricula in Matricula.objects.filter(turma=turma, aluno__perfil=Usuario.Perfil.ALUNO).select_related(
        "aluno", "turma", "transferida_de__turma", "transferida_para__turma",
    ):
        atual = matriculas.get(matricula.aluno_id)
        if atual is None or (matricula.inicio or date.min) > (atual.inicio or date.min):
            matriculas[matricula.aluno_id] = matricula
    cursando = [m.aluno for m in matriculas.values() if m.fim is None]
    apuracoes = {
        (item.aluno.pk, item.disciplina.pk): item
        for item in apurar(pares=[(a, d, turma.ano_letivo) for a in cursando for d in disciplinas])
    }
    alunos, faltantes = [], []
    for matricula in sorted(matriculas.values(), key=lambda m: (m.aluno.first_name, m.aluno.last_name, m.aluno.pk)):
        resultados = []
        if matricula.fim is None:
            for disciplina in disciplinas:
                item = apuracoes[(matricula.aluno_id, disciplina.pk)]
                fechado = item.fechamento is not None
                if not fechado:
                    faltantes.append(f"{matricula.aluno.nome_de_exibicao} · {_faltante(item)}")
                resultados.append({
                    "disciplina_id": disciplina.pk,
                    "nota_final": item.nota_final if fechado else None,
                    "resultado": item.resultado if fechado else None,
                })
        alunos.append({
            "id": matricula.aluno_id,
            "nome": matricula.aluno.nome_de_exibicao,
            "matricula": _descrever_matricula(matricula),
            "resultados": resultados,
            "resultado_final": resultado_geral(resultados=[r["resultado"] for r in resultados])
            if matricula.fim is None else None,
        })
    if not alunos:
        faltantes.append("Nenhum aluno matriculado na turma.")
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
    for matricula in _matriculas(aluno=aluno):
        ano = matricula.turma.ano_letivo
        if (de is None or ano.ano >= de) and (ate is None or ano.ano <= ate):
            por_ano.setdefault(ano, []).append(matricula)
    anos = []
    for ano_letivo, matriculas in por_ano.items():
        saida = _saida(matriculas)
        disciplinas = []
        for item in _apuracoes_do_ano(aluno=aluno, ano_letivo=ano_letivo, matriculas=matriculas):
            fechado = item.fechamento is not None
            if not fechado and saida is None:
                faltantes.append(_faltante(item))
            disciplinas.append({
                "disciplina": item.disciplina.nome,
                "nota_final": item.nota_final if fechado else None,
                "frequencia": item.frequencia if fechado else None,
                "resultado": item.resultado if fechado else None,
            })
        anos.append({
            "ano": ano_letivo.ano,
            "matriculas": [_descrever_matricula(m) for m in matriculas],
            "saida": saida,
            "disciplinas": disciplinas,
            "resultado_final": None if saida else resultado_geral(resultados=[d["resultado"] for d in disciplinas]),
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
