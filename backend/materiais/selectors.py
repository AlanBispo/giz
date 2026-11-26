from django.db.models import Exists, OuterRef, QuerySet

from atividades.selectors import vinculos_do_professor
from contas.models import Usuario
from escolas.models import Matricula

from .models import Material


def materiais_visiveis(*, usuario: Usuario) -> QuerySet[Material]:
    materiais = Material.objects.select_related("turma__ano_letivo", "disciplina")
    if usuario.perfil == Usuario.Perfil.PROFESSOR:
        return materiais.filter(Exists(vinculos_do_professor(professor=usuario).filter(
            turma_id=OuterRef("turma_id"), disciplina_id=OuterRef("disciplina_id"),
        )))
    if usuario.perfil == Usuario.Perfil.ALUNO:
        matriculas = Matricula.objects.filter(aluno=usuario, turma_id=OuterRef("turma_id"))
        return materiais.filter(Exists(matriculas.para_publicacao(data=OuterRef("publicado_em"))))
    return materiais.none()
