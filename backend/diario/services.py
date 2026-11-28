from django.core.exceptions import ValidationError
from django.db import transaction

from contas.models import Usuario

from .models import RegistroDiario
from .selectors import aulas_do_professor


@transaction.atomic
def registrar_conteudo(*, professor: Usuario, aula_id: int, conteudo: str, versao: int) -> None:
    aula = aulas_do_professor(professor=professor).select_for_update().get(pk=aula_id)
    if aula.cancelada:
        raise ValidationError({"conteudo": "A aula foi cancelada. O diário fica disponível para consulta."})
    registro = RegistroDiario.objects.filter(aula=aula).first()
    if versao != (registro.versao if registro else 0):
        raise ValidationError({"versao": "O conteúdo mudou. Reabra o registro antes de salvar."})
    if registro is None:
        RegistroDiario.objects.create(aula=aula, conteudo=conteudo)
    else:
        registro.conteudo = conteudo
        registro.versao += 1
        registro.save(update_fields=["conteudo", "versao"])
