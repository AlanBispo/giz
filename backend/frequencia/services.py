from datetime import date
from typing import TypedDict

from django.core.exceptions import ValidationError
from django.db import transaction

from calendario.selectors import aula_prevista
from escolas.models import Matricula, VinculoDocente

from .models import Chamada, Frequencia
from .selectors import alunos_da_chamada


class Marcacao(TypedDict):
    matricula: int
    presente: bool


class FolhaDeChamada(TypedDict):
    versao: int
    alunos: list[Matricula]
    aula_cancelada: bool


class ChamadaDesatualizada(Exception):
    pass


def _validar_data(*, vinculo: VinculoDocente, data: date) -> None:
    if data.year != vinculo.turma.ano_letivo.ano:
        raise ValidationError({"data": "Escolha uma data no ano letivo da turma."})


def _montar_folha(*, vinculo: VinculoDocente, data: date, aula_cancelada: bool = False) -> FolhaDeChamada:
    alunos = list(alunos_da_chamada(turma_id=vinculo.turma_id, disciplina_id=vinculo.disciplina_id, data=data))
    if alunos:
        versao = alunos[0].versao_chamada
    else:
        versao = Chamada.objects.filter(
            turma_id=vinculo.turma_id, disciplina_id=vinculo.disciplina_id, data=data,
        ).values_list("versao", flat=True).first()
    versao = versao or 0
    return {"versao": versao, "alunos": alunos, "aula_cancelada": aula_cancelada}


def consultar_chamada(*, vinculo: VinculoDocente, data: date) -> FolhaDeChamada:
    _validar_data(vinculo=vinculo, data=data)
    cancelada = aula_prevista(
        turma_id=vinculo.turma_id, disciplina_id=vinculo.disciplina_id, data=data,
    ).filter(cancelada=True).exists()
    return _montar_folha(vinculo=vinculo, data=data, aula_cancelada=cancelada)


@transaction.atomic
def salvar_chamada(
    *, vinculo: VinculoDocente, data: date, versao: int, marcacoes: list[Marcacao],
) -> FolhaDeChamada:
    _validar_data(vinculo=vinculo, data=data)
    cancelada = aula_prevista(
        turma_id=vinculo.turma_id, disciplina_id=vinculo.disciplina_id, data=data,
    ).select_for_update().values_list("cancelada", flat=True).first()
    if cancelada:
        raise ValidationError({"data": "A aula foi cancelada. As marcações anteriores ficam disponíveis para consulta."})

    chamada, _ = Chamada.objects.select_for_update().get_or_create(
        turma=vinculo.turma, disciplina=vinculo.disciplina, data=data,
    )
    if chamada.versao != versao:
        raise ChamadaDesatualizada

    matriculas = {marcacao["matricula"] for marcacao in marcacoes}
    if len(matriculas) != len(marcacoes):
        raise ValidationError({"marcacoes": "Informe uma marcação por aluno."})
    vigentes = Matricula.objects.select_for_update().filter(
        pk__in=matriculas, turma_id=vinculo.turma_id,
    ).vigentes_em(data=data)
    if len(vigentes) != len(matriculas):
        raise ValidationError({
            "marcacoes": "Há alunos fora da turma nesta data. Reabra a chamada para atualizar a lista."
        })

    Frequencia.objects.bulk_create(
        [Frequencia(chamada=chamada, matricula_id=item["matricula"], presente=item["presente"]) for item in marcacoes],
        update_conflicts=True,
        update_fields=["presente"],
        unique_fields=["chamada", "matricula"],
    )
    chamada.versao += 1
    chamada.save(update_fields=["versao"])
    return _montar_folha(vinculo=vinculo, data=data)
