import re
from unicodedata import category
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import models

from escolas.models import data_local_da_publicacao

_validar_url_web = URLValidator(schemes=["http", "https"])
_url_intranet = re.compile(
    r"https?://[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?(?::[0-9]{1,5})?(?:[/?#]\S*)?",
    re.IGNORECASE | re.ASCII,
)


def validar_url_material(valor: str) -> None:
    try:
        partes = urlsplit(valor)
        _ = partes.port
    except ValueError as erro:
        raise ValidationError("Informe um link HTTP ou HTTPS válido.") from erro

    if not partes.hostname or any(
        caractere == "\\" or caractere.isspace() or category(caractere).startswith("C")
        for caractere in valor
    ):
        raise ValidationError("Informe um link HTTP ou HTTPS válido.")

    if not _url_intranet.fullmatch(valor):
        _validar_url_web(valor)


class Material(models.Model):
    turma = models.ForeignKey("escolas.Turma", on_delete=models.PROTECT)
    disciplina = models.ForeignKey("escolas.Disciplina", on_delete=models.PROTECT)
    titulo = models.CharField(max_length=150)
    descricao = models.TextField(blank=True, max_length=2000)
    url = models.CharField(max_length=2048, validators=[validar_url_material])
    versao = models.PositiveIntegerField(default=1, editable=False)
    publicado_em = models.DateField(default=data_local_da_publicacao, editable=False, null=True)

    class Meta:
        ordering = ["-pk"]
