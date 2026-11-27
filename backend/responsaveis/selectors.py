from calendar import monthrange
from datetime import date
from zoneinfo import ZoneInfo

from django.db.models import Q, QuerySet
from django.utils import timezone

from contas.models import Usuario
from escolas.selectors import listar_pessoas_escolares

from .models import Area, VinculoResponsavel


def data_escolar() -> date:
    return timezone.localdate(timezone=ZoneInfo("America/Sao_Paulo"))


def data_limite_menoridade(*, hoje: date) -> date:
    ano = hoje.year - 18
    dia = hoje.day
    if dia == monthrange(hoje.year, hoje.month)[1]:
        dia = monthrange(ano, hoje.month)[1]
    return date(ano, hoje.month, dia)


def vinculos_vigentes(*, responsavel: Usuario, area: Area | None = None) -> QuerySet[VinculoResponsavel]:
    hoje = data_escolar()
    vinculos = VinculoResponsavel.objects.filter(
        responsavel=responsavel, responsavel__perfil=Usuario.Perfil.RESPONSAVEL, responsavel__is_active=True,
        aluno__perfil=Usuario.Perfil.ALUNO, aluno__is_active=True, aluno__data_nascimento__lte=hoje,
        encerrado_em__isnull=True,
    ).filter(
        Q(aluno__data_nascimento__gt=data_limite_menoridade(hoje=hoje))
        | (Q(revisado_por__isnull=False, revisado_em__isnull=False) & ~Q(fundamento_continuidade="")),
    )
    if area is not None:
        vinculos = vinculos.exclude(bloqueios__contains=[area])
        return vinculos.exclude(bloqueios__contains=[Area.NOTAS]) if area == Area.BOLETIM else vinculos

    return vinculos.exclude(bloqueios__contains=[Area.NOTAS, Area.FREQUENCIA, Area.ATIVIDADES])


def exige_revisao(*, vinculo: VinculoResponsavel) -> bool:
    nascimento = vinculo.aluno.data_nascimento
    return bool(
        not vinculo.encerrado_em and not vinculo.revisado_em and nascimento
        and nascimento <= data_limite_menoridade(hoje=data_escolar())
    )


def areas_permitidas(*, vinculo: VinculoResponsavel) -> set[str]:
    permitidas = set(Area.values) - set(vinculo.bloqueios)
    if Area.NOTAS in vinculo.bloqueios:
        permitidas.discard(Area.BOLETIM)
    return permitidas


def alunos_para_vinculo() -> QuerySet[Usuario]:
    return listar_pessoas_escolares().filter(perfil=Usuario.Perfil.ALUNO, is_active=True)


def responsaveis_para_vinculo() -> QuerySet[Usuario]:
    return Usuario.objects.filter(perfil=Usuario.Perfil.RESPONSAVEL, is_active=True).order_by("first_name", "pk")


def vinculos_para_gestao() -> QuerySet[VinculoResponsavel]:
    return VinculoResponsavel.objects.select_related("aluno", "responsavel", "conferido_por").order_by("aluno__first_name", "pk")
