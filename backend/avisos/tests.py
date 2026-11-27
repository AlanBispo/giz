from datetime import date, datetime, timezone
from unittest.mock import Mock, patch

from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from contas.models import Usuario
from escolas.models import AnoLetivo, Matricula, Turma
from escolas.services import transferir_aluno
from responsaveis.models import VinculoResponsavel


class AvisosTest(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.diretoria = Usuario.objects.create(username="dir", perfil="diretoria")
        cls.coordenacao = Usuario.objects.create(username="coord", perfil="coordenacao")
        cls.professor = Usuario.objects.create(username="prof", perfil="professor")
        cls.aluno = Usuario.objects.create(username="aluno", data_nascimento=date(2010, 5, 1))
        cls.outro = Usuario.objects.create(username="outro", data_nascimento=date(2011, 6, 1))
        cls.responsavel = Usuario.objects.create(username="resp", perfil="responsavel")
        ano = AnoLetivo.objects.create(ano=2026)
        cls.turma_a = Turma.objects.create(ano_letivo=ano, nome="7º A")
        cls.turma_c = Turma.objects.create(ano_letivo=ano, nome="7º C")
        cls.matricula = Matricula.objects.create(aluno=cls.aluno, turma=cls.turma_a)
        Matricula.objects.create(aluno=cls.outro, turma=cls.turma_c)
        cls.vinculo_a = VinculoResponsavel.objects.create(
            aluno=cls.aluno, responsavel=cls.responsavel, conferido_por=cls.diretoria,
            comprovacao="filiacao", referencia_identidade="ID-1", referencia_comprovacao="PT-1",
        )
        cls.vinculo_c = VinculoResponsavel.objects.create(
            aluno=cls.outro, responsavel=cls.responsavel, conferido_por=cls.diretoria,
            comprovacao="representacao", referencia_identidade="ID-1", referencia_comprovacao="PT-2",
        )

    def setUp(self) -> None:
        self.api = APIClient()
        self.lista = reverse("aviso-list")

    def publicar(self, *, turmas: list[int], geral: bool = False, dia: str = "2026-05-15", status: int = 201) -> dict:
        resposta = self.api.post(self.lista, {
            "titulo": "Comunicado", "mensagem": "Mensagem do aviso", "data": dia,
            "geral": geral, "turmas": turmas,
        }, format="json")
        self.assertEqual(resposta.status_code, status, resposta.json())
        return resposta.json()

    def detalhe(self, *, aviso: dict) -> str:
        return reverse("aviso-detail", args=[aviso["id"]])

    @patch("django.utils.timezone.now", return_value=datetime(2026, 5, 15, 15, tzinfo=timezone.utc))
    def test_lista_e_detalhe_aplicam_publico_data_e_vinculos(self, _agora: Mock) -> None:
        self.assertEqual(self.api.get(self.lista).status_code, 403)
        self.api.force_authenticate(self.professor)
        self.assertEqual(self.api.get(self.lista).status_code, 403)
        self.api.force_authenticate(self.coordenacao)
        geral = self.publicar(turmas=[], geral=True)
        futuro = self.publicar(turmas=[], geral=True, dia="2026-05-16")
        ambas = self.publicar(turmas=[self.turma_a.pk, self.turma_c.pk])
        somente_c = self.publicar(turmas=[self.turma_c.pk])
        somente_a = self.publicar(turmas=[self.turma_a.pk])
        self.assertEqual(ambas["nomes_turmas"], ["7º A (2026)", "7º C (2026)"])
        self.publicar(turmas=[self.turma_a.pk], geral=True, status=400)
        self.publicar(turmas=[], status=400)
        agendado = self.publicar(turmas=[self.turma_a.pk], dia="2027-01-10")
        self.assertEqual(agendado["nomes_turmas"], ["7º A (2026)"])
        self.assertEqual(self.api.get(self.detalhe(aviso=futuro)).status_code, 200)

        self.api.force_authenticate(self.aluno)
        self.publicar(turmas=[], geral=True, status=403)
        self.assertEqual(
            {item["id"] for item in self.api.get(self.lista).json()},
            {geral["id"], ambas["id"], somente_a["id"]},
        )
        self.assertEqual(self.api.get(self.detalhe(aviso=ambas)).json()["nomes_turmas"], ["7º A (2026)"])
        for item in (somente_c, futuro):
            self.assertEqual(self.api.get(self.detalhe(aviso=item)).status_code, 404)

        sessao = APIClient()
        sessao.force_login(self.responsavel)
        self.assertEqual(
            {item["id"] for item in sessao.get(self.lista).json()},
            {geral["id"], ambas["id"], somente_c["id"], somente_a["id"]},
        )
        self.api.force_authenticate(self.diretoria)
        rota_a = reverse("responsaveis-vinculo", args=[self.vinculo_a.pk])
        self.assertEqual(self.api.patch(rota_a, {
            "acao": "restricao", "bloqueios": ["avisos"], "referencia_restricao": "DEC-01", "restricao_base": None,
        }, format="json").status_code, 200)
        self.assertEqual(sessao.get(self.detalhe(aviso=somente_a)).status_code, 404)
        self.assertEqual(sessao.get(self.detalhe(aviso=ambas)).json()["nomes_turmas"], ["7º C (2026)"])
        rota_c = reverse("responsaveis-vinculo", args=[self.vinculo_c.pk])
        self.assertEqual(self.api.patch(rota_c, {"acao": "encerrar"}, format="json").status_code, 200)
        self.assertEqual(sessao.get(self.lista).json(), [])
        self.assertEqual(sessao.get(self.detalhe(aviso=geral)).status_code, 404)

    def test_aviso_retrodatado_respeita_saida_da_turma(self) -> None:
        self.api.force_authenticate(self.coordenacao)
        with patch("django.utils.timezone.now", return_value=datetime(2026, 5, 14, 15, tzinfo=timezone.utc)):
            antigo = self.publicar(turmas=[self.turma_a.pk], dia="2026-05-14")
        transferir_aluno(origem=self.matricula, destino=self.turma_c, vigencia=date(2026, 5, 15))
        with patch("django.utils.timezone.now", return_value=datetime(2026, 5, 15, 15, tzinfo=timezone.utc)):
            retrodatado = self.publicar(turmas=[self.turma_a.pk], dia="2026-05-14")
            destino = self.publicar(turmas=[self.turma_c.pk])
            self.api.force_authenticate(self.aluno)
            self.assertEqual(
                {item["id"] for item in self.api.get(self.lista).json()}, {antigo["id"], destino["id"]},
            )
            self.assertEqual(self.api.get(self.detalhe(aviso=retrodatado)).status_code, 404)
