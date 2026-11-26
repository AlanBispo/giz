from django.core.exceptions import ValidationError
from django.db import transaction

from atividades.selectors import vinculos_do_professor
from contas.models import Usuario

from .models import Material
from .selectors import materiais_visiveis


class MaterialDesatualizado(Exception):
    pass


def publicar_material(
    *, professor: Usuario, turma: int, disciplina: int, titulo: str, url: str, descricao: str = "",
) -> Material:
    vinculo = vinculos_do_professor(professor=professor).select_related(
        "turma__ano_letivo", "disciplina",
    ).filter(turma_id=turma, disciplina_id=disciplina).first()
    if vinculo is None:
        raise ValidationError({"turma": "Selecione uma combinação de turma e disciplina em que você atua."})
    return Material.objects.create(
        turma=vinculo.turma, disciplina=vinculo.disciplina, titulo=titulo, url=url, descricao=descricao,
    )


@transaction.atomic
def atualizar_material(
    *, professor: Usuario, material_id: int, versao: int, alteracoes: dict[str, str],
) -> Material:
    material = materiais_visiveis(usuario=professor).select_for_update(of=("self",), no_key=True).get(pk=material_id)
    if material.versao != versao:
        raise MaterialDesatualizado
    for campo, valor in alteracoes.items():
        setattr(material, campo, valor)
    if alteracoes:
        material.versao += 1
        material.save(update_fields=["versao", *alteracoes])
    return material
