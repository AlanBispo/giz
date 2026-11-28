from datetime import date, datetime, timezone
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from contas.models import Usuario
from escolas.models import AnoLetivo, Bimestre, Disciplina, Escola, Matricula, Turma, VinculoDocente
from escolas.services import transferir_aluno
from notas.models import Nota

from .models import Entrega, Publicacao


class EntregasTest(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        Escola.objects.create(nome="Escola")
        cls.professor = Usuario.objects.create(username="professor", perfil=Usuario.Perfil.PROFESSOR)
        cls.professor_externo = Usuario.objects.create(username="prof-externo", perfil=Usuario.Perfil.PROFESSOR)
        cls.aluno = Usuario.objects.create(username="aluno", perfil=Usuario.Perfil.ALUNO)
        cls.colega = Usuario.objects.create(username="colega", perfil=Usuario.Perfil.ALUNO)
        ano = AnoLetivo.objects.create(ano=2026)
        cls.bimestre = Bimestre.objects.create(ano_letivo=ano, numero=2)
        cls.turma = Turma.objects.create(ano_letivo=ano, nome="7º A")
        cls.destino = Turma.objects.create(ano_letivo=ano, nome="7º C")
        cls.disciplina = Disciplina.objects.create(nome="Matemática")
        VinculoDocente.objects.create(professor=cls.professor, turma=cls.turma, disciplina=cls.disciplina)
        cls.matricula = Matricula.objects.create(aluno=cls.aluno, turma=cls.turma)
        cls.matricula_colega = Matricula.objects.create(aluno=cls.colega, turma=cls.turma)
        cls.publicacao = Publicacao.objects.create(
            turma=cls.turma, disciplina=cls.disciplina, bimestre=cls.bimestre, tipo="atividade",
            titulo="Exercício", data=date(2026, 5, 14), publicada_em=date(2026, 5, 13),
            prazo_entrega=date(2026, 5, 15), valor="2.00",
        )

    def setUp(self) -> None:
        self.api = APIClient()
        self.entrega = reverse("publicacao-entrega", args=[self.publicacao.pk])
        self.detalhe = reverse("publicacao-detail", args=[self.publicacao.pk])
        self.lancamento = reverse("nota-lancamento", args=[self.publicacao.pk])

    def test_entrega_zero_e_historico_apos_transferencia_retroativa(self) -> None:
        self.api.force_authenticate(self.aluno)
        with patch("django.utils.timezone.now", return_value=datetime(2026, 5, 16, 2, 59, tzinfo=timezone.utc)):
            self.assertTrue(self.api.get(self.detalhe).json()["pode_entregar"])
            resposta = self.api.post(self.entrega, {"resposta": "Minha solução"}, format="json")
            self.assertEqual(resposta.status_code, 200, resposta.json())
            self.assertEqual(resposta.json()["resposta"], "Minha solução")
            self.assertTrue(resposta.json()["enviada_em"])
            repetida = self.api.post(self.entrega, {"resposta": "Minha solução"}, format="json")
            self.assertEqual(repetida.json(), resposta.json())
            self.assertEqual(self.api.post(self.entrega, {"resposta": "Outra"}, format="json").status_code, 400)
            entregue = self.api.get(self.detalhe).json()
            self.assertEqual(entregue["resposta_enviada"], "Minha solução")
            self.assertIsNone(entregue["nota_aluno"])
            self.assertFalse(entregue["pode_entregar"])

        self.api.force_authenticate(self.colega)
        self.assertIsNone(self.api.get(self.detalhe).json()["resposta_enviada"])
        self.api.force_authenticate(self.professor_externo)
        self.assertEqual(self.api.get(self.lancamento).status_code, 404)

        transferir_aluno(origem=self.matricula, destino=self.destino, vigencia=date(2026, 5, 12))
        self.api.force_authenticate(self.professor)
        inicio = self.api.get(self.lancamento).json()
        self.assertEqual(
            {item["matricula"]: item["resposta_enviada"] for item in inicio["alunos"]},
            {self.matricula.pk: "Minha solução", self.matricula_colega.pk: None},
        )
        for matricula, esperado in ((self.matricula_colega, 400), (self.matricula, 200)):
            nota = self.api.patch(self.lancamento, {
                "versao": inicio["publicacao"]["versao"],
                "notas": [{"matricula": matricula.pk, "valor": "0.00"}],
            }, format="json")
            self.assertEqual(nota.status_code, esperado, nota.json())
        self.assertEqual(Nota.objects.count(), 1)
        self.assertEqual(Entrega.objects.count(), 1)

        self.api.force_authenticate(self.aluno)
        corrigida = self.api.get(self.detalhe).json()
        self.assertEqual((corrigida["resposta_enviada"], corrigida["nota_aluno"]), ("Minha solução", "0.00"))
        [linha] = self.api.get(reverse("meu-boletim")).json()["linhas"]
        self.assertEqual(linha["nota"], "0.00")

    def test_aluno_pode_entregar_apos_retornar_a_turma_dentro_do_prazo(self) -> None:
        destino = transferir_aluno(origem=self.matricula, destino=self.destino, vigencia=date(2026, 5, 14))
        self.api.force_authenticate(self.aluno)
        with patch("django.utils.timezone.now", return_value=datetime(2026, 5, 15, 15, tzinfo=timezone.utc)):
            self.assertFalse(self.api.get(self.detalhe).json()["pode_entregar"])
            self.assertEqual(self.api.post(self.entrega, {"resposta": "Texto"}, format="json").status_code, 400)
            transferir_aluno(origem=destino, destino=self.turma, vigencia=date(2026, 5, 15))
            self.assertTrue(self.api.get(self.detalhe).json()["pode_entregar"])
            resposta = self.api.post(self.entrega, {"resposta": "Texto"}, format="json")
            self.assertEqual(resposta.status_code, 200, resposta.json())

        self.assertEqual(Entrega.objects.get().matricula_id, self.matricula.pk)

    def test_publicacao_antiga_e_prazo_em_sao_paulo(self) -> None:
        antiga = Publicacao.objects.create(
            turma=self.turma, disciplina=self.disciplina, bimestre=self.bimestre, tipo="atividade",
            titulo="Sem entrega", data=date(2026, 5, 14), publicada_em=None, valor="1.00",
        )
        self.api.force_authenticate(self.professor)
        self.assertEqual(self.api.post(self.entrega, {"resposta": "Texto"}, format="json").status_code, 403)

        self.api.force_authenticate(self.colega)
        with patch("django.utils.timezone.now", return_value=datetime(2026, 5, 16, 3, tzinfo=timezone.utc)):
            self.assertFalse(self.api.get(self.detalhe).json()["pode_entregar"])
            resposta = self.api.post(self.entrega, {"resposta": "Texto"}, format="json")
            self.assertEqual(resposta.status_code, 400)
            self.assertEqual(self.api.post(
                reverse("publicacao-entrega", args=[antiga.pk]), {"resposta": "Texto"}, format="json",
            ).status_code, 400)
            self.assertIsNone(self.api.get(reverse("publicacao-detail", args=[antiga.pk])).json()["prazo_entrega"])
        self.assertFalse(Entrega.objects.exists())
