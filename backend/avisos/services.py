from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction

from escolas.models import Turma

from .models import Aviso


@transaction.atomic
def publicar_aviso(
    *, titulo: str, mensagem: str, data: date, geral: bool, turmas: list[Turma],
) -> Aviso:
    if geral and turmas:
        raise ValidationError({"turmas": "Um aviso geral é enviado a toda a escola."})
    if not geral and not turmas:
        raise ValidationError({"turmas": "Escolha ao menos uma turma."})
    aviso = Aviso.objects.create(titulo=titulo, mensagem=mensagem, data=data, geral=geral)
    aviso.turmas.set(turmas)
    return aviso
