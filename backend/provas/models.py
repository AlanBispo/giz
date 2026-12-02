from django.db import models


class ProvaOnline(models.Model):
    publicacao = models.OneToOneField(
        "atividades.Publicacao", on_delete=models.CASCADE, related_name="prova_online",
    )
    abre_em = models.DateTimeField()
    fecha_em = models.DateTimeField()

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(fecha_em__gt=models.F("abre_em")), name="prova_janela_valida"),
        ]


class Questao(models.Model):
    prova = models.ForeignKey(ProvaOnline, on_delete=models.CASCADE, related_name="questoes")
    ordem = models.PositiveSmallIntegerField()
    enunciado = models.TextField(max_length=5000)
    valor = models.DecimalField(max_digits=5, decimal_places=2)

    class Meta:
        ordering = ("ordem",)
        constraints = [
            models.UniqueConstraint(fields=["prova", "ordem"], name="questao_ordem_unica"),
            models.CheckConstraint(condition=models.Q(valor__gt=0), name="questao_valor_positivo"),
        ]


class EnvioProva(models.Model):
    prova = models.ForeignKey(ProvaOnline, on_delete=models.PROTECT, related_name="envios")
    matricula = models.ForeignKey("escolas.Matricula", on_delete=models.PROTECT)
    enviada_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["prova", "matricula"], name="envio_prova_unico"),
        ]


class RespostaQuestao(models.Model):
    envio = models.ForeignKey(EnvioProva, on_delete=models.CASCADE, related_name="respostas")
    questao = models.ForeignKey(Questao, on_delete=models.PROTECT)
    texto = models.TextField(max_length=5000, blank=True)
    pontos = models.DecimalField(max_digits=5, decimal_places=2, null=True)

    class Meta:
        ordering = ("questao__ordem",)
        constraints = [
            models.UniqueConstraint(fields=["envio", "questao"], name="resposta_unica_por_questao"),
            models.CheckConstraint(
                condition=models.Q(pontos__isnull=True) | models.Q(pontos__gte=0), name="resposta_pontos_validos",
            ),
        ]
