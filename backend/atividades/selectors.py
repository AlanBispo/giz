from collections import defaultdict
from decimal import Decimal

from django.db.models import Case, Exists, OuterRef, Q, QuerySet, Subquery, Sum, When

from contas.models import Usuario
from escolas.models import Bimestre, Disciplina, Matricula, Turma, VinculoDocente, data_local_da_publicacao
from notas.models import Nota

from .models import Entrega, Publicacao


def vinculos_do_professor(*, professor: Usuario) -> QuerySet[VinculoDocente]:
    return VinculoDocente.objects.filter(professor=professor)


def contexto_docente(*, professor: Usuario) -> list[dict]:
    vinculos = list(vinculos_do_professor(professor=professor).select_related(
        "turma__ano_letivo", "disciplina"
    ).order_by("-turma__ano_letivo__ano", "turma__nome", "disciplina__nome", "pk"))
    bimestres = defaultdict(list)
    for bimestre in Bimestre.objects.filter(ano_letivo_id__in={
        vinculo.turma.ano_letivo_id for vinculo in vinculos
    }):
        bimestres[bimestre.ano_letivo_id].append(bimestre)

    return [
        {"vinculo": vinculo, "bimestres": bimestres[vinculo.turma.ano_letivo_id]}
        for vinculo in vinculos
    ]


def publicacoes_visiveis(*, usuario: Usuario) -> QuerySet[Publicacao]:
    publicacoes = Publicacao.objects.select_related("turma__ano_letivo", "disciplina", "bimestre").annotate(
        aplicada_no_giz=Exists(Publicacao.objects.filter(pk=OuterRef("pk"), prova_online__isnull=False)),
    )
    if usuario.perfil == Usuario.Perfil.PROFESSOR:
        return publicacoes.filter(Exists(vinculos_do_professor(professor=usuario).filter(
            turma_id=OuterRef("turma_id"), disciplina_id=OuterRef("disciplina_id"),
        )))
    if usuario.perfil == Usuario.Perfil.ALUNO:
        hoje = data_local_da_publicacao()
        matriculas = Matricula.objects.filter(aluno=usuario, turma_id=OuterRef("turma_id"))
        inscritas_na_publicacao = matriculas.para_publicacao(data=OuterRef("publicada_em"))
        entregas = Entrega.objects.filter(publicacao_id=OuterRef("pk"), matricula__aluno=usuario)
        notas = Nota.objects.filter(publicacao_id=OuterRef("pk"), matricula__aluno=usuario)
        return publicacoes.filter(Exists(inscritas_na_publicacao) | Exists(entregas)).annotate(
            enviada_em=Subquery(entregas.order_by("pk").values("enviada_em")[:1]),
            resposta_enviada=Subquery(entregas.order_by("pk").values("resposta")[:1]),
            nota_aluno=Subquery(notas.order_by("pk").values("valor")[:1]),
            pode_entregar=Case(
                When(Q(prazo_entrega__gte=hoje)
                     & Exists(matriculas.vigentes_em(data=hoje)) & ~Exists(entregas) & ~Exists(notas), then=True),
                default=False,
            ),
        )
    return publicacoes.none()


def bloquear_publicacao_docente(*, professor: Usuario, publicacao_id: int) -> Publicacao:
    return publicacoes_visiveis(usuario=professor).select_for_update(
        of=("self",), no_key=True,
    ).get(pk=publicacao_id)


def publicacoes_do_periodo(
    *, turma: Turma, disciplina: Disciplina, bimestre: Bimestre
) -> QuerySet[Publicacao]:
    return Publicacao.objects.filter(turma=turma, disciplina=disciplina, bimestre=bimestre)


def somar_atividades(*, publicacoes: QuerySet[Publicacao]) -> Decimal:
    return publicacoes.filter(tipo=Publicacao.Tipo.ATIVIDADE).aggregate(
        total=Sum("valor", default=Decimal("0.00"))
    )["total"]


def ha_periodo_acima_do_limite(*, limite: Decimal) -> bool:
    return (
        Publicacao.objects.filter(tipo=Publicacao.Tipo.ATIVIDADE)
        .order_by()
        .values("turma_id", "disciplina_id", "bimestre_id")
        .annotate(total=Sum("valor"))
        .filter(total__gt=limite)
        .exists()
    )
