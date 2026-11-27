from django.db import models


class RegistroDiario(models.Model):
    aula = models.OneToOneField(
        "calendario.ItemCalendario", on_delete=models.PROTECT, related_name="registro_diario",
    )
    conteudo = models.TextField(max_length=5000)
    versao = models.PositiveIntegerField(default=1)
