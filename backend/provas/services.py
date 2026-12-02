from datetime import datetime
from decimal import Decimal
from typing import TypedDict

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import DateField, Value
from django.utils import timezone

from atividades.models import Publicacao
from contas.models import Usuario
from escolas.models import Matricula, data_local_da_publicacao
from notas.models import Nota
from notas.services import LancamentoDesatualizado, salvar_lancamento

from .models import EnvioProva, ProvaOnline, Questao, RespostaQuestao
from .selectors import provas_visiveis


class QuestaoInformada(TypedDict):
    enunciado: str
    valor: Decimal


class RespostaInformada(TypedDict):
    questao: int
    texto: str


class PontuacaoInformada(TypedDict):
    questao: int
    pontos: Decimal


def _decimal(valor: Decimal) -> str:
    return f"{valor:.2f}".replace(".", ",")


def _bloquear_prova(*, usuario: Usuario, publicacao_id: int) -> Publicacao:
    return provas_visiveis(usuario=usuario).select_for_update(of=("self",), no_key=True).get(pk=publicacao_id)


@transaction.atomic
def salvar_prova(
    *, professor: Usuario, publicacao_id: int, abre_em: datetime, fecha_em: datetime,
    questoes: list[QuestaoInformada],
) -> ProvaOnline:
    publicacao = _bloquear_prova(usuario=professor, publicacao_id=publicacao_id)
    prova = ProvaOnline.objects.filter(publicacao=publicacao).first()
    if prova is not None and EnvioProva.objects.filter(prova=prova).exists():
        raise ValidationError({"non_field_errors": "A prova já recebeu respostas e não pode mais ser alterada."})
    if prova is not None and timezone.now() >= prova.abre_em and (
        abre_em != prova.abre_em
        or [(q.enunciado, q.valor) for q in prova.questoes.all()] != [(q["enunciado"], q["valor"]) for q in questoes]
    ):
        raise ValidationError({"non_field_errors": "Depois da abertura, só o encerramento da prova pode mudar."})
    if fecha_em <= abre_em:
        raise ValidationError({"fecha_em": "O encerramento deve ser posterior à abertura."})
    total = sum((questao["valor"] for questao in questoes), Decimal("0"))
    if total != publicacao.valor:
        raise ValidationError({"questoes": (
            f"A soma dos valores das questões ({_decimal(total)}) deve ser igual ao valor da prova "
            f"({_decimal(publicacao.valor)})."
        )})

    if prova is None:
        prova = ProvaOnline(publicacao=publicacao)
    prova.abre_em, prova.fecha_em = abre_em, fecha_em
    prova.save()
    existentes = list(prova.questoes.all())
    prova.questoes.filter(ordem__gt=len(questoes)).delete()
    for questao, dados in zip(existentes, questoes):
        questao.enunciado, questao.valor = dados["enunciado"], dados["valor"]
    Questao.objects.bulk_update(existentes[:len(questoes)], ["enunciado", "valor"])
    Questao.objects.bulk_create([
        Questao(prova=prova, ordem=ordem, enunciado=dados["enunciado"], valor=dados["valor"])
        for ordem, dados in enumerate(questoes[len(existentes):], start=len(existentes) + 1)
    ])
    return prova


@transaction.atomic
def enviar_prova(*, aluno: Usuario, publicacao_id: int, respostas: list[RespostaInformada]) -> EnvioProva:
    publicacao = _bloquear_prova(usuario=aluno, publicacao_id=publicacao_id)
    prova = ProvaOnline.objects.get(publicacao=publicacao)
    informadas = {resposta["questao"]: resposta["texto"] for resposta in respostas}
    if len(informadas) != len(respostas):
        raise ValidationError({"respostas": "Envie uma única resposta para cada questão."})
    envio = EnvioProva.objects.filter(prova=prova, matricula__aluno=aluno).first()
    if envio is not None:
        if dict(envio.respostas.values_list("questao_id", "texto")) != informadas:
            raise ValidationError({"respostas": "A prova já foi enviada. O reenvio não está disponível."})
        return envio

    Usuario.objects.select_for_update(no_key=True).get(pk=aluno.pk)
    matriculas = Matricula.objects.filter(aluno=aluno, turma=publicacao.turma)
    matricula = matriculas.para_publicacao(
        data=Value(publicacao.publicada_em, output_field=DateField()),
    ).first()
    if matricula is None:
        raise Publicacao.DoesNotExist
    if not matriculas.vigentes_em(data=data_local_da_publicacao()).exists():
        raise ValidationError({"respostas": "O envio só está disponível durante a matrícula na turma."})
    agora = timezone.now()
    if agora < prova.abre_em:
        raise ValidationError({"respostas": "A prova ainda não está aberta."})
    if agora > prova.fecha_em:
        raise ValidationError({"respostas": "O prazo da prova terminou."})
    if Nota.objects.filter(publicacao=publicacao, matricula__aluno=aluno).exists():
        raise ValidationError({"respostas": "Esta prova já tem nota lançada."})
    questoes = set(prova.questoes.values_list("pk", flat=True))
    if set(informadas) != questoes:
        raise ValidationError({"respostas": "A prova foi alterada. Recarregue a página antes de enviar."})

    envio = EnvioProva.objects.create(prova=prova, matricula=matricula)
    RespostaQuestao.objects.bulk_create([
        RespostaQuestao(envio=envio, questao_id=questao, texto=texto) for questao, texto in informadas.items()
    ])
    return envio


@transaction.atomic
def corrigir_envio(
    *, professor: Usuario, publicacao_id: int, envio_id: int, versao: int, pontos: list[PontuacaoInformada],
) -> None:
    publicacao = _bloquear_prova(usuario=professor, publicacao_id=publicacao_id)
    if publicacao.versao != versao:
        raise LancamentoDesatualizado
    envio = EnvioProva.objects.get(pk=envio_id, prova__publicacao=publicacao)
    respostas = {resposta.questao_id: resposta for resposta in envio.respostas.select_related("questao")}
    informados = {item["questao"]: item["pontos"] for item in pontos}
    if len(informados) != len(pontos) or set(informados) != set(respostas):
        raise ValidationError({"pontos": "Informe os pontos de cada questão da prova."})
    for questao, valor in informados.items():
        resposta = respostas[questao]
        if not Decimal("0") <= valor <= resposta.questao.valor:
            raise ValidationError({"pontos": (
                f"Os pontos da questão {resposta.questao.ordem} devem estar entre 0 e "
                f"{_decimal(resposta.questao.valor)}."
            )})
        resposta.pontos = valor
    RespostaQuestao.objects.bulk_update(respostas.values(), ["pontos"])
    salvar_lancamento(
        professor=professor, publicacao_id=publicacao.pk, versao=versao,
        notas=[{"matricula": envio.matricula_id, "valor": sum(informados.values(), Decimal("0"))}],
        pela_prova_online=True,
    )
