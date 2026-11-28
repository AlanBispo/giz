from datetime import date

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from escolas.models import Bimestre, Disciplina, Turma

from .models import ItemCalendario


def registrar_item(
    *, tipo: str, bimestre: Bimestre, data: date, turma: Turma | None = None,
    disciplina: Disciplina | None = None, titulo: str = "",
) -> ItemCalendario:
    if data.year != bimestre.ano_letivo.ano:
        raise ValidationError({"data": "Escolha uma data no ano letivo do bimestre."})
    if turma is not None and turma.ano_letivo_id != bimestre.ano_letivo_id:
        raise ValidationError({"turma": "Escolha uma turma do ano letivo do bimestre."})
    if tipo == ItemCalendario.Tipo.AULA and (turma is None or disciplina is None):
        raise ValidationError({"non_field_errors": "Informe a turma e a disciplina da aula."})
    if tipo != ItemCalendario.Tipo.AULA and disciplina is not None:
        raise ValidationError({"disciplina": "A disciplina só se aplica a aulas previstas."})
    if tipo == ItemCalendario.Tipo.DIA_LETIVO and turma is not None:
        raise ValidationError({"turma": "O dia letivo se aplica a toda a escola."})
    if tipo == ItemCalendario.Tipo.EVENTO and not titulo:
        raise ValidationError({"titulo": "Informe o título do evento."})
    if tipo != ItemCalendario.Tipo.EVENTO and titulo:
        raise ValidationError({"titulo": "O título só se aplica a eventos."})
    return _criar_item(tipo=tipo, bimestre=bimestre, data=data, turma=turma, disciplina=disciplina, titulo=titulo)


def _criar_item(**campos: object) -> ItemCalendario:
    try:
        with transaction.atomic():
            return ItemCalendario.objects.create(**campos)
    except IntegrityError as erro:
        restricao = getattr(getattr(erro.__cause__, "diag", None), "constraint_name", None)
        if restricao == "calendario_aula_unica":
            raise ValidationError({"data": "Já há uma aula dessa turma e disciplina nessa data."}) from erro
        if restricao == "calendario_dia_letivo_unico":
            raise ValidationError({"data": "Essa data já foi cadastrada como dia letivo."}) from erro
        raise


@transaction.atomic
def cancelar_aula(
    *, item_id: int, data_reposicao: date | None = None, bimestre_reposicao: Bimestre | None = None,
) -> ItemCalendario:
    aula = ItemCalendario.objects.select_for_update().get(pk=item_id, tipo=ItemCalendario.Tipo.AULA)
    if (data_reposicao is None) != (bimestre_reposicao is None):
        raise ValidationError({"non_field_errors": "Informe a data e o bimestre da reposição."})
    if data_reposicao is not None and bimestre_reposicao is not None:
        if data_reposicao == aula.data:
            raise ValidationError({"data_reposicao": "Escolha uma data diferente da aula cancelada."})
        if (bimestre_reposicao.ano_letivo_id != aula.bimestre.ano_letivo_id
                or data_reposicao.year != bimestre_reposicao.ano_letivo.ano):
            raise ValidationError({"data_reposicao": "A reposição deve ficar no mesmo ano letivo da aula."})
        reposicao = ItemCalendario.objects.filter(reposicao_de=aula).first()
        if reposicao is None:
            _criar_item(
                tipo=ItemCalendario.Tipo.AULA, turma_id=aula.turma_id, disciplina_id=aula.disciplina_id,
                data=data_reposicao, bimestre=bimestre_reposicao, reposicao_de=aula,
            )
        elif reposicao.data != data_reposicao or reposicao.bimestre_id != bimestre_reposicao.pk:
            raise ValidationError({"data_reposicao": "Essa aula já tem uma reposição. Para remarcar, cancele a reposição."})

    if not aula.cancelada:
        aula.cancelada = True
        aula.save(update_fields=["cancelada"])
    return aula
