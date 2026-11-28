from datetime import date
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from atividades.models import Entrega, Publicacao
from contas.models import Usuario
from escolas.models import AnoLetivo, Bimestre, Disciplina, Escola, Matricula, Turma
from frequencia.models import Chamada, Frequencia
from notas.models import Nota


class ResponsaveisTest(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.diretoria = Usuario.objects.create(username="dir", perfil="diretoria")
        cls.coordenacao = Usuario.objects.create(username="coord", perfil="coordenacao")
        cls.aluno = Usuario.objects.create(username="aluno")
        cls.outro = Usuario.objects.create(username="outro")
        cls.responsaveis = [Usuario.objects.create(
            username=f"resp-{i}", perfil="responsavel",
        ) for i in range(3)]
        Escola.objects.create(nome="Escola")
        ano = AnoLetivo.objects.create(ano=2026)
        turma = Turma.objects.create(ano_letivo=ano, nome="7º A")
        disciplina = Disciplina.objects.create(nome="Matemática")
        matricula = Matricula.objects.create(aluno=cls.aluno, turma=turma)
        publicacao = Publicacao.objects.create(
            turma=turma, disciplina=disciplina, bimestre=Bimestre.objects.create(ano_letivo=ano, numero=2),
            titulo="Atividade", data=date(2026, 5, 10), prazo_entrega=date(2026, 5, 20), tipo="atividade", valor=2,
        )
        Entrega.objects.create(publicacao=publicacao, matricula=matricula, resposta="RESPOSTA PRIVADA")
        Nota.objects.create(publicacao=publicacao, matricula=matricula, valor=0)
        chamada = Chamada.objects.create(turma=turma, disciplina=disciplina, data=date(2026, 5, 10))
        Frequencia.objects.create(chamada=chamada, matricula=matricula, presente=False)

    def setUp(self) -> None:
        self.api = APIClient()
        self.gestao = reverse("responsaveis-gestao")
        self.acesso = reverse("responsaveis-acompanhamento", args=[self.aluno.pk])
        self.entrada = {
            "aluno": self.aluno.pk, "responsavel": self.responsaveis[0].pk, "comprovacao": "filiacao",
            "referencia_identidade": "PT-01", "referencia_comprovacao": "PT-02",
            "nascimento_conferido": "2010-05-20",
        }

    def test_conta_e_comprovacao_sao_exclusivas_da_diretoria(self) -> None:
        rota = reverse("responsaveis-contas")
        conta = {"nome": "Responsável", "email": "responsavel@example.com", "senha": "gW7733f1!asd"}
        self.api.force_authenticate(self.coordenacao)
        self.assertEqual(self.api.post(rota, conta, format="json").status_code, 403)
        self.assertEqual(self.api.post(self.gestao, self.entrada, format="json").status_code, 403)
        self.api.force_authenticate(self.diretoria)
        criada = self.api.post(rota, conta, format="json")
        self.assertEqual(criada.status_code, 201, criada.json())
        usuario = Usuario.objects.get(pk=criada.json()["id"])
        self.assertTrue(usuario.check_password(conta["senha"]))
        self.assertEqual(usuario.perfil, "responsavel")
        self.assertEqual(self.api.post(self.gestao, {
            **self.entrada, "referencia_comprovacao": "",
        }, format="json").status_code, 400)
        self.assertEqual(self.api.post(self.gestao, {
            **self.entrada, "nascimento_conferido": "2099-01-01",
        }, format="json").status_code, 400)
        self.aluno.refresh_from_db()
        self.assertIsNone(self.aluno.data_nascimento)

    @patch("responsaveis.selectors.data_escolar", new=lambda: date(2026, 5, 20))
    @patch("responsaveis.services.data_escolar", new=lambda: date(2026, 5, 20))
    def test_vinculos_multiplos_restritos_e_revogados_na_mesma_sessao(self) -> None:
        self.api.force_authenticate(self.diretoria)
        vinculos = []
        for pessoa in self.responsaveis:
            resposta = self.api.post(self.gestao, {**self.entrada, "responsavel": pessoa.pk}, format="json")
            self.assertEqual(resposta.status_code, 201, resposta.json())
            self.assertEqual(resposta.json()["conferido_por"], self.diretoria.pk)
            self.assertTrue(resposta.json()["conferido_em"])
            vinculos.append(resposta.json()["id"])
        self.assertEqual(self.api.post(self.gestao, {**self.entrada, "aluno": self.outro.pk}, format="json").status_code, 201)
        self.aluno.refresh_from_db()
        self.assertEqual(self.aluno.data_nascimento, date(2010, 5, 20))

        sessao = APIClient()
        sessao.force_login(self.responsaveis[0])
        self.assertEqual(len(sessao.get(reverse("responsaveis-alunos")).json()), 2)
        dados = sessao.get(self.acesso).json()
        self.assertEqual(dados["boletim"]["linhas"][0]["nota"], "0.00")
        self.assertEqual(dados["boletim"]["escola"], "Escola")
        self.assertEqual(dados["boletim"]["aluno"], self.aluno.nome_de_exibicao)
        self.assertNotIn("frequencia", dados["boletim"])
        self.assertEqual(dados["notas"][0]["valor"], "0.00")
        self.assertFalse(dados["frequencia"][0]["presente"])
        self.assertTrue(dados["atividades"][0]["corrigida"])
        self.assertNotIn("RESPOSTA PRIVADA", str(dados))
        self.assertNotIn("resposta_enviada", dados["atividades"][0])
        self.assertNotIn("referencia_identidade", dados)
        self.assertEqual(sessao.post(self.acesso, {}, format="json").status_code, 405)

        rota = reverse("responsaveis-vinculo", args=[vinculos[0]])
        restricao_atividades = self.api.patch(rota, {
            "acao": "restricao", "bloqueios": ["atividades"], "referencia_restricao": "DEC-AA",
            "restricao_base": None,
        }, format="json")
        self.assertEqual(restricao_atividades.status_code, 200)
        dados = sessao.get(self.acesso).json()
        self.assertNotIn("atividades", dados)
        self.assertNotIn("prazo_entrega", dados["notas"][0]["publicacao"])
        restricao = self.api.patch(rota, {
            "acao": "restricao", "bloqueios": ["notas", "frequencia"], "referencia_restricao": "DEC-01",
            "restricao_base": restricao_atividades.json()["restricao_em"],
        }, format="json")
        self.assertEqual(restricao.status_code, 200, restricao.json())
        self.assertEqual(self.api.patch(rota, {
            "acao": "restricao", "bloqueios": [], "referencia_restricao": "DEC-02", "restricao_base": None,
        }, format="json").status_code, 409)
        dados = sessao.get(self.acesso).json()
        self.assertNotIn("notas", dados)
        self.assertNotIn("frequencia", dados)
        self.assertNotIn("boletim", dados)
        self.assertIn("atividades", dados)
        self.assertEqual(self.api.patch(rota, {
            "acao": "restricao", "bloqueios": ["notas", "frequencia", "atividades"],
            "referencia_restricao": "DEC-02", "restricao_base": restricao.json()["restricao_em"],
        }, format="json").status_code, 200)
        self.assertEqual(sessao.get(self.acesso).status_code, 404)
        self.assertEqual(sessao.get(reverse("responsaveis-alunos")).json()[0]["id"], self.outro.pk)
        self.assertEqual(self.api.patch(rota, {"acao": "encerrar"}, format="json").status_code, 200)
        self.assertEqual(sessao.get(self.acesso).status_code, 404)
        self.assertEqual(sessao.get(reverse("responsaveis-alunos")).json()[0]["id"], self.outro.pk)
        sessao.force_login(self.responsaveis[1])
        self.assertEqual(sessao.get(self.acesso).status_code, 200)

    def test_acesso_cessa_na_maioridade_e_exige_fundamento(self) -> None:
        self.api.force_authenticate(self.diretoria)
        sessao = APIClient()
        sessao.force_login(self.responsaveis[0])
        patch_selectors = "responsaveis.selectors.data_escolar"
        patch_services = "responsaveis.services.data_escolar"
        with patch(patch_selectors, return_value=date(2026, 5, 19)), patch(patch_services, return_value=date(2026, 5, 19)):
            criada = self.api.post(self.gestao, {**self.entrada, "nascimento_conferido": "2008-05-20"}, format="json")
            self.assertEqual(criada.status_code, 201, criada.json())
            self.assertEqual(sessao.get(self.acesso).status_code, 200)
        rota = reverse("responsaveis-vinculo", args=[criada.json()["id"]])
        with patch(patch_selectors, return_value=date(2026, 5, 20)), patch(patch_services, return_value=date(2026, 5, 20)):
            self.assertEqual(sessao.get(self.acesso).status_code, 404)
            self.assertTrue(self.api.get(self.gestao).json()["vinculos"][0]["exige_revisao"])
            self.assertEqual(self.api.patch(rota, {"acao": "continuar"}, format="json").status_code, 400)
            self.assertEqual(self.api.patch(rota, {
                "acao": "continuar", "fundamento_continuidade": "Fundamento registrado no prontuário.",
            }, format="json").status_code, 200)
            self.assertEqual(sessao.get(self.acesso).status_code, 200)
