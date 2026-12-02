from django.db.models import OuterRef, QuerySet, Subquery
from django.utils import timezone

from atividades.models import Publicacao
from atividades.selectors import publicacoes_visiveis
from contas.models import Usuario
from escolas.models import Matricula, data_local_da_publicacao
from notas.models import Nota

from .models import EnvioProva, ProvaOnline


def provas_visiveis(*, usuario: Usuario) -> QuerySet[Publicacao]:
    return publicacoes_visiveis(usuario=usuario).filter(tipo=Publicacao.Tipo.PROVA)


def prova_da_publicacao(*, publicacao: Publicacao) -> ProvaOnline | None:
    return ProvaOnline.objects.filter(publicacao=publicacao).prefetch_related("questoes").first()


def envio_do_aluno(*, prova: ProvaOnline, aluno: Usuario) -> EnvioProva | None:
    return (
        EnvioProva.objects.filter(prova=prova, matricula__aluno=aluno)
        .prefetch_related("respostas")
        .first()
    )


def envios_da_prova(*, prova: ProvaOnline) -> list[EnvioProva]:
    notas = Nota.objects.filter(publicacao_id=prova.publicacao_id, matricula_id=OuterRef("matricula_id"))
    return list(
        EnvioProva.objects.filter(prova=prova)
        .select_related("matricula__aluno")
        .prefetch_related("respostas")
        .annotate(nota=Subquery(notas.values("valor")[:1]))
        .order_by("matricula__aluno__first_name", "matricula__aluno__last_name", "pk")
    )


def prova_para_o_aluno(*, aluno: Usuario, publicacao: Publicacao) -> dict:
    prova = prova_da_publicacao(publicacao=publicacao)
    if prova is None:
        raise ProvaOnline.DoesNotExist
    envio = envio_do_aluno(prova=prova, aluno=aluno)
    nota = Nota.objects.filter(publicacao=publicacao, matricula__aluno=aluno).values_list("valor", flat=True).first()
    agora = timezone.now()
    aberta = prova.abre_em <= agora <= prova.fecha_em
    matriculado = Matricula.objects.filter(
        aluno=aluno, turma_id=publicacao.turma_id,
    ).vigentes_em(data=data_local_da_publicacao()).exists()
    return {
        "publicacao": publicacao,
        "abre_em": prova.abre_em,
        "fecha_em": prova.fecha_em,
        "questoes": list(prova.questoes.all()) if aberta or envio is not None else [],
        "envio": envio,
        "nota": nota,
        "pode_enviar": aberta and matriculado and envio is None and nota is None,
    }


def prova_para_o_professor(*, publicacao: Publicacao) -> dict:
    prova = prova_da_publicacao(publicacao=publicacao)
    return {
        "publicacao": publicacao,
        "prova": prova,
        "envios": [] if prova is None else envios_da_prova(prova=prova),
    }
