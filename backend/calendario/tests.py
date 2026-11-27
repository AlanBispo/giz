from datetime import date

from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from contas.models import Usuario
from escolas.models import AnoLetivo, Bimestre, Disciplina, Matricula, Turma, VinculoDocente
from escolas.services import transferir_aluno
from frequencia.models import Chamada

from .models import ItemCalendario


class CalendarioTest(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.coordenacao = Usuario.objects.create(username="coordenacao", perfil=Usuario.Perfil.COORDENACAO)
        cls.diretoria = Usuario.objects.create(username="diretoria", perfil=Usuario.Perfil.DIRETORIA)
        cls.professor = Usuario.objects.create(username="professor", perfil=Usuario.Perfil.PROFESSOR)
        cls.aluno = Usuario.objects.create(username="aluno", perfil=Usuario.Perfil.ALUNO)
        ano = AnoLetivo.objects.create(ano=2026)
        outro_ano = AnoLetivo.objects.create(ano=2027)
        cls.bimestre = Bimestre.objects.create(ano_letivo=ano, numero=2)
        cls.bimestre_reposicao = Bimestre.objects.create(ano_letivo=ano, numero=3)
        cls.outro_bimestre = Bimestre.objects.create(ano_letivo=outro_ano, numero=1)
        cls.turma = Turma.objects.create(ano_letivo=ano, nome="7º A")
        cls.outra_turma = Turma.objects.create(ano_letivo=ano, nome="7º C")
        cls.turma_outro_ano = Turma.objects.create(ano_letivo=outro_ano, nome="8º A")
        cls.disciplina = Disciplina.objects.create(nome="Matemática")
        cls.vinculo = VinculoDocente.objects.create(
            turma=cls.turma, disciplina=cls.disciplina, professor=cls.professor,
        )
        cls.matricula = Matricula.objects.create(aluno=cls.aluno, turma=cls.turma)

    def setUp(self) -> None:
        self.api = APIClient()
        self.lista = reverse("calendario-list")
        self.aula = {
            "tipo": "aula", "data": "2026-05-14", "bimestre": self.bimestre.pk,
            "turma": self.turma.pk, "disciplina": self.disciplina.pk,
        }

    def criar(self, *, dados: dict, status: int = 201) -> dict:
        resposta = self.api.post(self.lista, dados, format="json")
        self.assertEqual(resposta.status_code, status, resposta.json())
        return resposta.json()

    def cancelar(self, *, item: int, dados: dict, status: int = 200) -> dict:
        resposta = self.api.post(reverse("calendario-cancelamento", args=[item]), dados, format="json")
        self.assertEqual(resposta.status_code, status, resposta.json())
        return resposta.json()

    def test_registra_itens_com_anos_bimestres_e_permissoes_existentes(self) -> None:
        self.assertEqual(self.api.get(self.lista).status_code, 403)
        for usuario in (self.aluno, self.professor):
            self.api.force_authenticate(usuario)
            self.criar(dados=self.aula, status=403)
            self.assertEqual(self.api.get(reverse("calendario-opcoes")).status_code, 403)

        self.api.force_authenticate(self.coordenacao)
        dia = self.criar(dados={
            "tipo": "dia_letivo", "data": "2026-05-14", "bimestre": self.bimestre.pk,
        })
        self.assertEqual((dia["tipo"], dia["ano"], dia["numero_bimestre"]), ("dia_letivo", 2026, 2))
        self.assertIsNone(dia["nome_turma"])
        evento = self.criar(dados={
            "tipo": "evento", "data": "2026-05-14", "bimestre": self.bimestre.pk,
            "titulo": "Feira", "turma": self.turma.pk,
        })
        self.assertEqual(evento["nome_turma"], "7º A")
        self.cancelar(item=evento["id"], dados={}, status=404)

        self.api.force_authenticate(self.diretoria)
        aula = self.criar(dados=self.aula)
        self.assertEqual(aula["nome_disciplina"], "Matemática")
        self.assertFalse(aula["chamada_registrada"])
        self.criar(dados=self.aula, status=400)
        for dados in ({"bimestre": self.outro_bimestre.pk}, {"turma": self.turma_outro_ano.pk}, {"disciplina": None}):
            self.criar(dados={**self.aula, **dados}, status=400)
        opcoes = self.api.get(reverse("calendario-opcoes")).json()
        self.assertEqual({bimestre["numero"] for bimestre in opcoes["bimestres"]}, {1, 2, 3})

    def test_remarcacao_atomica_e_previsao_usam_a_mesma_unidade_da_chamada(self) -> None:
        self.api.force_authenticate(self.coordenacao)
        original = self.criar(dados=self.aula)
        ocupada = self.criar(dados={**self.aula, "data": "2026-05-15"})
        self.criar(dados={**self.aula, "data": "2026-07-20", "turma": self.outra_turma.pk})
        self.cancelar(item=original["id"], dados={
            "data_reposicao": ocupada["data"], "bimestre_reposicao": self.bimestre.pk,
        }, status=400)
        self.assertFalse(ItemCalendario.objects.get(pk=original["id"]).cancelada)

        self.api.force_authenticate(self.professor)
        self.cancelar(item=original["id"], dados={}, status=403)
        self.api.force_authenticate(self.diretoria)
        self.cancelar(item=original["id"], dados={"data_reposicao": "2026-07-20"}, status=400)
        self.assertTrue(self.cancelar(item=original["id"], dados={})["cancelada"])
        reposicao = {"data_reposicao": "2026-07-20", "bimestre_reposicao": self.bimestre_reposicao.pk}
        for _ in range(2):
            cancelada = self.cancelar(item=original["id"], dados=reposicao)
            self.assertEqual(cancelada["reposicao_em"], "2026-07-20")
        self.assertEqual(ItemCalendario.objects.count(), 4)
        [nova] = [item for item in self.api.get(self.lista).json() if item["data_original"] == "2026-05-14"]
        self.assertEqual((nova["nome_turma"], nova["numero_bimestre"]), ("7º A", 3))
        self.assertFalse(nova["chamada_registrada"])

        self.api.force_authenticate(self.professor)
        folha = reverse("frequencia-chamada", args=[self.vinculo.pk, "2026-07-20"])
        marcada = self.api.patch(folha, {
            "versao": 0, "marcacoes": [{"matricula": self.matricula.pk, "presente": True}],
        }, format="json")
        self.assertEqual(marcada.status_code, 200, marcada.json())
        itens = {item["id"]: item for item in self.api.get(self.lista).json()}
        self.assertTrue(itens[nova["id"]]["chamada_registrada"])
        self.assertFalse(itens[ocupada["id"]]["chamada_registrada"])
        self.assertTrue(itens[original["id"]]["cancelada"])
        antiga = reverse("frequencia-chamada", args=[self.vinculo.pk, original["data"]])
        self.assertTrue(self.api.get(antiga).json()["aula_cancelada"])
        recusada = self.api.patch(antiga, {
            "versao": 0, "marcacoes": [{"matricula": self.matricula.pk, "presente": False}],
        }, format="json")
        self.assertEqual(recusada.status_code, 400, recusada.json())
        self.assertFalse(Chamada.objects.filter(data=original["data"]).exists())

        self.api.force_authenticate(self.coordenacao)
        self.cancelar(item=nova["id"], dados={**reposicao, "data_reposicao": "2026-07-21"})
        itens = {item["id"]: item for item in self.api.get(self.lista).json()}
        self.assertEqual(itens[original["id"]]["reposicao_em"], "2026-07-20")
        self.assertTrue(itens[original["id"]]["reposicao_cancelada"])
        self.assertEqual(itens[nova["id"]]["reposicao_em"], "2026-07-21")
        self.assertFalse(itens[nova["id"]]["reposicao_cancelada"])

    def test_cancelamento_mantem_chamada_ja_registrada_em_consulta(self) -> None:
        self.api.force_authenticate(self.coordenacao)
        aula = self.criar(dados=self.aula)
        rota = reverse("frequencia-chamada", args=[self.vinculo.pk, aula["data"]])
        self.api.force_authenticate(self.professor)
        resposta = self.api.patch(rota, {
            "versao": 0, "marcacoes": [{"matricula": self.matricula.pk, "presente": True}],
        }, format="json")
        self.assertEqual(resposta.status_code, 200, resposta.json())

        self.api.force_authenticate(self.coordenacao)
        self.assertTrue(self.cancelar(item=aula["id"], dados={})["chamada_registrada"])
        self.api.force_authenticate(self.professor)
        chamada = self.api.get(rota).json()
        self.assertTrue(chamada["aula_cancelada"])
        self.assertTrue(chamada["alunos"][0]["presente"])

    def test_aluno_ve_turma_conforme_vigencia_e_professor_ve_turmas_de_seus_vinculos(self) -> None:
        self.api.force_authenticate(self.diretoria)
        geral = self.criar(dados={
            "tipo": "evento", "data": "2026-05-15", "bimestre": self.bimestre.pk, "titulo": "Feira",
        })
        fora_do_ano = self.criar(dados={
            "tipo": "dia_letivo", "data": "2027-02-15", "bimestre": self.outro_bimestre.pk,
        })
        origem_antes = self.criar(dados=self.aula)
        origem_depois = self.criar(dados={**self.aula, "data": "2026-05-15"})
        destino_antes = self.criar(dados={**self.aula, "turma": self.outra_turma.pk})
        destino = self.criar(dados={**self.aula, "data": "2026-05-15", "turma": self.outra_turma.pk})
        self.cancelar(item=origem_antes["id"], dados={
            "data_reposicao": "2026-05-20", "bimestre_reposicao": self.bimestre.pk,
        })
        self.cancelar(item=destino_antes["id"], dados={
            "data_reposicao": "2026-05-16", "bimestre_reposicao": self.bimestre.pk,
        })
        transferir_aluno(origem=self.matricula, destino=self.outra_turma, vigencia=date(2026, 5, 15))

        self.api.force_authenticate(self.aluno)
        itens = {item["id"]: item for item in self.api.get(self.lista).json()}
        [reposicao_destino] = [item for item in itens.values() if item["eh_reposicao"]]
        self.assertEqual(
            set(itens), {geral["id"], origem_antes["id"], destino["id"], reposicao_destino["id"]},
        )
        self.assertEqual(reposicao_destino["data"], "2026-05-16")
        self.assertIsNone(reposicao_destino["data_original"])
        self.assertIsNone(itens[origem_antes["id"]]["reposicao_em"])

        self.api.force_authenticate(self.professor)
        itens = {item["id"]: item for item in self.api.get(self.lista).json()}
        [reposicao_origem] = [item for item in itens.values() if item["eh_reposicao"]]
        self.assertEqual(
            set(itens), {geral["id"], origem_antes["id"], origem_depois["id"], reposicao_origem["id"]},
        )
        self.assertEqual(itens[origem_antes["id"]]["reposicao_em"], "2026-05-20")
        self.api.force_authenticate(self.coordenacao)
        self.assertIn(fora_do_ano["id"], {item["id"] for item in self.api.get(self.lista).json()})
