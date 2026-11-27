from django.contrib.postgres.expressions import ArraySubquery
from django.db.models import CharField, Exists, OuterRef, Q, QuerySet, Value
from django.db.models.functions import Cast, Concat, Greatest

from contas.models import Usuario
from escolas.models import Matricula, Turma, data_local_da_publicacao
from responsaveis.models import Area
from responsaveis.selectors import vinculos_vigentes

from .models import Aviso


def avisos_visiveis(*, usuario: Usuario) -> QuerySet[Aviso]:
    avisos = Aviso.objects.alias(data_publica=Greatest("data", "publicado_em"))
    turmas = Turma.objects.filter(avisos=OuterRef("pk")).annotate(
        identificacao=Concat("nome", Value(" ("), Cast("ano_letivo__ano", CharField()), Value(")")),
    ).order_by("nome", "ano_letivo__ano", "pk")

    if usuario.perfil not in (Usuario.Perfil.COORDENACAO, Usuario.Perfil.DIRETORIA):
        avisos = avisos.filter(data_publica__lte=data_local_da_publicacao())
        if usuario.perfil == Usuario.Perfil.ALUNO:
            matriculas = Matricula.objects.filter(aluno=usuario)
        elif usuario.perfil == Usuario.Perfil.RESPONSAVEL:
            vinculos = vinculos_vigentes(responsavel=usuario, area=Area.AVISOS)
            avisos = avisos.filter(Exists(vinculos))
            matriculas = Matricula.objects.filter(aluno_id__in=vinculos.values("aluno_id"))
        else:
            return avisos.none()

        matriculas_do_aviso = matriculas.filter(turma__avisos=OuterRef("pk")).vigentes_em(
            data=OuterRef("data_publica"),
        )
        avisos = avisos.filter(Q(geral=True) | Exists(matriculas_do_aviso))
        turmas = turmas.filter(Exists(matriculas.filter(turma_id=OuterRef("pk")).vigentes_em(
            data=OuterRef(OuterRef("data_publica")),
        )))

    return avisos.annotate(nomes_turmas=ArraySubquery(turmas.values("identificacao")))
