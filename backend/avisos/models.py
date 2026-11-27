from django.db import models

from escolas.models import data_local_da_publicacao


class Aviso(models.Model):
    titulo = models.CharField(max_length=150)
    mensagem = models.TextField(max_length=5000)
    data = models.DateField()
    publicado_em = models.DateField(default=data_local_da_publicacao, editable=False)
    geral = models.BooleanField()
    turmas = models.ManyToManyField("escolas.Turma", related_name="avisos", blank=True)

    class Meta:
        ordering = ["-data", "-pk"]
