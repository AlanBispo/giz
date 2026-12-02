from decimal import Decimal
from typing import TypedDict

from django.core.exceptions import ValidationError
from django.db import transaction

from atividades.selectors import bloquear_publicacao_docente
from contas.models import Usuario
from provas.models import EnvioProva

from .models import Nota
from .selectors import Lancamento, matriculas_para_lancamento, montar_lancamento


class NotaInformada(TypedDict):
    matricula: int
    valor: Decimal


class LancamentoDesatualizado(Exception):
    pass


@transaction.atomic
def consultar_lancamento(*, professor: Usuario, publicacao_id: int) -> Lancamento:
    publicacao = bloquear_publicacao_docente(professor=professor, publicacao_id=publicacao_id)
    return montar_lancamento(publicacao=publicacao)


@transaction.atomic
def salvar_lancamento(
    *, professor: Usuario, publicacao_id: int, versao: int, notas: list[NotaInformada],
    pela_prova_online: bool = False,
) -> Lancamento:
    publicacao = bloquear_publicacao_docente(professor=professor, publicacao_id=publicacao_id)
    if publicacao.versao != versao:
        raise LancamentoDesatualizado

    matriculas = {nota["matricula"] for nota in notas}
    if len(matriculas) != len(notas):
        raise ValidationError({"notas": "Informe apenas uma nota para cada aluno."})
    vigentes = matriculas_para_lancamento(publicacao=publicacao).select_for_update().filter(pk__in=matriculas)
    if len(vigentes) != len(matriculas):
        raise ValidationError({"notas": "Selecione apenas alunos matriculados nesta turma."})
    if publicacao.prazo_entrega is not None and any(not aluno.tem_entrega and not aluno.tem_nota for aluno in vigentes):
        raise ValidationError({"notas": "Lance notas somente para alunos que já entregaram a atividade."})
    if not pela_prova_online and EnvioProva.objects.filter(
        prova__publicacao=publicacao, matricula__aluno_id__in=[matricula.aluno_id for matricula in vigentes],
    ).exists():
        raise ValidationError({"notas": "Corrija na tela da prova on-line a nota de quem enviou a prova pelo Giz."})
    if any(not Decimal("0.00") <= nota["valor"] <= publicacao.valor for nota in notas):
        maximo = str(publicacao.valor).replace(".", ",")
        raise ValidationError({"notas": f"As notas devem estar entre 0 e {maximo}."})

    Nota.objects.bulk_create(
        [Nota(publicacao=publicacao, matricula_id=nota["matricula"], valor=nota["valor"]) for nota in notas],
        update_conflicts=True,
        update_fields=["valor"],
        unique_fields=["publicacao", "matricula"],
    )
    publicacao.versao += 1
    publicacao.save(update_fields=["versao"])
    return montar_lancamento(publicacao=publicacao)
