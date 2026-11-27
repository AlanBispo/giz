from datetime import date, datetime

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from contas.models import Usuario

from .models import VinculoResponsavel
from .selectors import alunos_para_vinculo, data_escolar, data_limite_menoridade, responsaveis_para_vinculo


class RestricaoDesatualizada(Exception):
    pass


@transaction.atomic
def habilitar_vinculo(
    *, diretoria: Usuario, aluno: Usuario, responsavel: Usuario, comprovacao: str,
    referencia_identidade: str, referencia_comprovacao: str, nascimento_conferido: date,
) -> VinculoResponsavel:
    aluno = alunos_para_vinculo().select_for_update().get(pk=aluno.pk)
    responsavel = responsaveis_para_vinculo().get(pk=responsavel.pk)
    if nascimento_conferido > data_escolar():
        raise ValidationError({"nascimento_conferido": "A data de nascimento deve ser hoje ou anterior."})
    if aluno.data_nascimento and aluno.data_nascimento != nascimento_conferido:
        raise ValidationError({"nascimento_conferido": "A data diverge da já conferida no prontuário."})
    if VinculoResponsavel.objects.filter(aluno=aluno, responsavel=responsavel).exists():
        raise ValidationError({"responsavel": "Já existe um vínculo registrado para este aluno e responsável."})
    if aluno.data_nascimento is None:
        aluno.data_nascimento = nascimento_conferido
        aluno.save(update_fields=["data_nascimento"])
    return VinculoResponsavel.objects.create(
        aluno=aluno, responsavel=responsavel, comprovacao=comprovacao,
        referencia_identidade=referencia_identidade, referencia_comprovacao=referencia_comprovacao,
        conferido_por=diretoria,
    )


@transaction.atomic
def atualizar_vinculo(
    *, diretoria: Usuario, vinculo_id: int, acao: str, bloqueios: list[str] | None = None,
    referencia_restricao: str = "", fundamento_continuidade: str = "",
    restricao_base: datetime | None = None,
) -> VinculoResponsavel:
    vinculo = VinculoResponsavel.objects.select_for_update().get(pk=vinculo_id)
    if vinculo.encerrado_em:
        if acao == "encerrar":
            return vinculo
        raise ValidationError({"acao": "O vínculo está encerrado."})

    agora = timezone.now()
    if acao == "encerrar":
        vinculo.encerrado_por = diretoria
        vinculo.encerrado_em = agora
        campos = ["encerrado_por", "encerrado_em"]
    elif acao == "restricao":
        if vinculo.restricao_em != restricao_base:
            raise RestricaoDesatualizada
        if bloqueios is None or not referencia_restricao:
            raise ValidationError({"referencia_restricao": "Indique as áreas bloqueadas e a referência da decisão."})
        vinculo.bloqueios = sorted(set(bloqueios))
        vinculo.referencia_restricao = referencia_restricao
        vinculo.restricao_por = diretoria
        vinculo.restricao_em = agora
        campos = ["bloqueios", "referencia_restricao", "restricao_por", "restricao_em"]
    else:
        nascimento = vinculo.aluno.data_nascimento
        if nascimento is None or nascimento > data_limite_menoridade(hoje=data_escolar()):
            raise ValidationError({"acao": "A revisão de continuidade ocorre após a maioridade."})
        if not fundamento_continuidade:
            raise ValidationError({"fundamento_continuidade": "Registre o fundamento da continuidade."})
        vinculo.fundamento_continuidade = fundamento_continuidade
        vinculo.revisado_por = diretoria
        vinculo.revisado_em = agora
        campos = ["fundamento_continuidade", "revisado_por", "revisado_em"]
    vinculo.save(update_fields=campos)
    return vinculo
