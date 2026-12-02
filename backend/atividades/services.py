from decimal import Decimal

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import DateField, Value
from django.db.models.deletion import ProtectedError

from contas.models import Usuario
from escolas.models import Bimestre, Disciplina, Escola, Matricula, Turma, data_local_da_publicacao
from notas.models import Nota
from notas.selectors import maior_nota_da_publicacao

from .models import Entrega, Publicacao
from .selectors import (
    bloquear_publicacao_docente, publicacoes_do_periodo, publicacoes_visiveis,
    somar_atividades, vinculos_do_professor,
)


class PublicacaoDesatualizada(Exception):
    pass


def validar_periodo_docente(
    *, professor: Usuario, turma: Turma, disciplina: Disciplina, bimestre: Bimestre
) -> None:
    if not vinculos_do_professor(professor=professor).filter(turma=turma, disciplina=disciplina).exists():
        raise PermissionDenied("Você não leciona essa disciplina nessa turma.")
    if bimestre.ano_letivo_id != turma.ano_letivo_id:
        raise ValidationError({"bimestre": "Selecione um bimestre do ano letivo da turma."})


@transaction.atomic
def salvar_publicacao(
    *, professor: Usuario, dados: dict, publicacao_id: int | None = None, versao: int | None = None
) -> Publicacao:
    escola = Escola.objects.select_for_update().get()
    publicacao = (
        Publicacao()
        if publicacao_id is None
        else bloquear_publicacao_docente(professor=professor, publicacao_id=publicacao_id)
    )
    if publicacao_id is not None and publicacao.versao != versao:
        raise PublicacaoDesatualizada
    campos_contexto = ("turma_id", "disciplina_id", "bimestre_id", "tipo")
    contexto_anterior = tuple(getattr(publicacao, campo) for campo in campos_contexto)
    era_prova = publicacao.tipo == Publicacao.Tipo.PROVA
    valor_anterior = publicacao.valor
    for campo, valor in dados.items():
        setattr(publicacao, campo, valor)

    if publicacao.prazo_entrega is not None:
        if publicacao.tipo != Publicacao.Tipo.ATIVIDADE:
            raise ValidationError({"prazo_entrega": "Somente atividades podem exigir entrega."})
        if publicacao.prazo_entrega < publicacao.data:
            raise ValidationError({"prazo_entrega": "Informe um prazo igual ou posterior à data da atividade."})
    turma, disciplina, bimestre = publicacao.turma, publicacao.disciplina, publicacao.bimestre
    validar_periodo_docente(professor=professor, turma=turma, disciplina=disciplina, bimestre=bimestre)
    outras = publicacoes_do_periodo(turma=turma, disciplina=disciplina, bimestre=bimestre).exclude(
        pk=publicacao.pk,
    )
    if publicacao.tipo == Publicacao.Tipo.PROVA:
        if outras.filter(tipo=Publicacao.Tipo.PROVA).exists():
            raise ValidationError({"tipo": "Já existe uma prova para essa turma, disciplina e bimestre."})
        publicacao.valor = valor_anterior if era_prova else escola.pontos_prova
    else:
        if publicacao.valor is None or (era_prova and "valor" not in dados):
            raise ValidationError({"valor": "Informe o valor da atividade."})
        saldo = escola.pontos_atividades - somar_atividades(publicacoes=outras)
        if publicacao.valor > saldo:
            raise ValidationError({"valor": "O valor excede o saldo de pontos de atividades do bimestre."})
    if publicacao_id is not None:
        contexto_mudou = contexto_anterior != tuple(getattr(publicacao, campo) for campo in campos_contexto)
        if Entrega.objects.filter(publicacao=publicacao).exists() and (
            contexto_mudou or publicacao.prazo_entrega is None
        ):
            raise ValidationError({"non_field_errors": "Preserve o contexto e o prazo da atividade com entregas."})
        if contexto_mudou and Publicacao.objects.filter(pk=publicacao.pk, prova_online__isnull=False).exists():
            raise ValidationError({
                "non_field_errors": "Turma, disciplina, bimestre e tipo não podem mudar em uma prova aplicada no Giz."
            })
        maior_nota = maior_nota_da_publicacao(publicacao_id=publicacao_id)
        if maior_nota is not None:
            if contexto_mudou:
                raise ValidationError({
                    "non_field_errors": "Turma, disciplina, bimestre e tipo não podem mudar após o lançamento de notas."
                })
            if publicacao.valor < maior_nota:
                raise ValidationError({"valor": "O valor não pode ficar abaixo de uma nota lançada."})
        if publicacao.turma_id != contexto_anterior[0]:
            publicacao.publicada_em = data_local_da_publicacao()
        publicacao.versao += 1
    publicacao.save()
    return publicacao


@transaction.atomic
def entregar_atividade(*, aluno: Usuario, publicacao_id: int, resposta: str) -> Entrega:
    publicacao = publicacoes_visiveis(usuario=aluno).select_for_update(of=("self",), no_key=True).get(pk=publicacao_id)
    entrega = Entrega.objects.filter(publicacao=publicacao, matricula__aluno=aluno).first()
    if entrega is not None:
        if entrega.resposta != resposta:
            raise ValidationError({"resposta": "Esta atividade já foi entregue. O reenvio não está disponível."})
        return entrega

    Usuario.objects.select_for_update(no_key=True).get(pk=aluno.pk)
    matriculas = Matricula.objects.filter(aluno=aluno, turma=publicacao.turma)
    matricula = matriculas.para_publicacao(
        data=Value(publicacao.publicada_em, output_field=DateField()),
    ).first()
    if matricula is None:
        raise Publicacao.DoesNotExist
    hoje = data_local_da_publicacao()
    if not matriculas.vigentes_em(data=hoje).exists():
        raise ValidationError({"resposta": "O envio só está disponível durante a matrícula na turma."})
    if publicacao.prazo_entrega is None:
        raise ValidationError({"resposta": "Esta publicação não recebe entregas."})
    if hoje > publicacao.prazo_entrega:
        raise ValidationError({"resposta": "O prazo da atividade terminou."})
    if Nota.objects.filter(publicacao=publicacao, matricula__aluno=aluno).exists():
        raise ValidationError({"resposta": "Esta atividade já foi corrigida."})
    return Entrega.objects.create(publicacao=publicacao, matricula=matricula, resposta=resposta)


@transaction.atomic
def excluir_publicacao(*, professor: Usuario, publicacao_id: int, versao: int) -> None:
    Escola.objects.select_for_update().get()
    publicacao = bloquear_publicacao_docente(professor=professor, publicacao_id=publicacao_id)
    if publicacao.versao != versao:
        raise PublicacaoDesatualizada
    try:
        publicacao.delete()
    except ProtectedError as erro:
        raise ValidationError({
            "non_field_errors": "Uma publicação com notas lançadas, entregas ou envios de prova on-line não pode ser excluída."
        }) from erro


@transaction.atomic
def consultar_saldo(
    *, professor: Usuario, turma: Turma, disciplina: Disciplina, bimestre: Bimestre
) -> dict[str, Decimal]:
    validar_periodo_docente(professor=professor, turma=turma, disciplina=disciplina, bimestre=bimestre)
    escola = Escola.objects.select_for_update().get()
    total = somar_atividades(publicacoes=publicacoes_do_periodo(
        turma=turma, disciplina=disciplina, bimestre=bimestre
    ))
    return {"saldo": escola.pontos_atividades - total, "pontos_prova": escola.pontos_prova}
