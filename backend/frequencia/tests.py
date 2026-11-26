from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from contas.models import Usuario
from escolas.models import AnoLetivo, Disciplina, Matricula, Turma, VinculoDocente

from .models import Chamada, Frequencia


class FrequenciaTest(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        ano = AnoLetivo.objects.create(ano=2027)
        cls.turma = Turma.objects.create(ano_letivo=ano, nome="7º A")
        cls.outra_turma = Turma.objects.create(ano_letivo=ano, nome="7º B")
        disciplina = Disciplina.objects.create(nome="História")
        cls.professor = Usuario.objects.create_user(username="professor", perfil=Usuario.Perfil.PROFESSOR)
        cls.outro_professor = Usuario.objects.create_user(username="outro", perfil=Usuario.Perfil.PROFESSOR)
        cls.aluno = Usuario.objects.create_user(username="alex", first_name="Alex")
        cls.colega = Usuario.objects.create_user(username="cris", first_name="Cris")
        cls.externo = Usuario.objects.create_user(username="sam", first_name="Sam")
        cls.coordenacao = Usuario.objects.create_user(username="coord", perfil=Usuario.Perfil.COORDENACAO)
        cls.diretoria = Usuario.objects.create_user(username="direcao", perfil=Usuario.Perfil.DIRETORIA)
        cls.vinculo = VinculoDocente.objects.create(professor=cls.professor, turma=cls.turma, disciplina=disciplina)
        cls.vinculo_compartilhado = VinculoDocente.objects.create(
            professor=cls.outro_professor, turma=cls.turma, disciplina=disciplina,
        )
        cls.outro_vinculo = VinculoDocente.objects.create(
            professor=cls.outro_professor, turma=cls.outra_turma, disciplina=disciplina,
        )
        cls.matricula = Matricula.objects.create(aluno=cls.aluno, turma=cls.turma)
        cls.matricula_colega = Matricula.objects.create(aluno=cls.colega, turma=cls.turma)
        cls.matricula_externa = Matricula.objects.create(aluno=cls.externo, turma=cls.outra_turma)

    def setUp(self) -> None:
        self.api = APIClient()
        self.chamada = reverse("frequencia-chamada", args=[self.vinculo.pk, "2027-03-10"])
        self.faltas = reverse("frequencia-minhas-faltas")
        self.por_turma = reverse("frequencia-da-turma", args=[self.turma.pk])

    def test_lanca_e_corrige_a_mesma_chamada_sem_duplicar_registros(self) -> None:
        self.api.force_login(self.professor)
        original = self.api.get(self.chamada).json()
        self.assertEqual(original["versao"], 0)
        self.assertEqual([aluno["presente"] for aluno in original["alunos"]], [None, None])
        self.assertFalse(Chamada.objects.exists())
        marcacao = {"matricula": self.matricula.pk, "presente": False}
        resultado = self.api.patch(self.chamada, {"versao": 0, "marcacoes": [marcacao]}, format="json")
        self.assertEqual(resultado.status_code, 200, resultado.json())
        self.assertEqual([aluno["presente"] for aluno in resultado.json()["alunos"]], [False, None])

        self.api.force_login(self.outro_professor)
        compartilhada = reverse("frequencia-chamada", args=[self.vinculo_compartilhado.pk, "2027-03-10"])
        self.assertEqual(self.api.get(compartilhada).json(), resultado.json())
        correcao = {**marcacao, "presente": True}
        antiga = self.api.patch(compartilhada, {"versao": 0, "marcacoes": [correcao]}, format="json")
        self.assertEqual(antiga.status_code, 409)
        atual = self.api.patch(compartilhada, {"versao": 1, "marcacoes": [correcao]}, format="json")
        self.assertEqual(atual.status_code, 200, atual.json())
        self.assertEqual(atual.json()["versao"], 2)
        self.assertEqual(Chamada.objects.count(), 1)
        self.assertEqual(list(Frequencia.objects.values_list("presente", flat=True)), [True])

    def test_rejeita_vinculo_alheio_matricula_externa_duplicidade_e_data_fora_do_ano(self) -> None:
        self.api.force_login(self.professor)
        vinculos = self.api.get(reverse("frequencia-vinculos"))
        self.assertEqual([item["id"] for item in vinculos.json()], [self.vinculo.pk])
        alheia = reverse("frequencia-chamada", args=[self.outro_vinculo.pk, "2027-03-10"])
        marcacao = {"matricula": self.matricula.pk, "presente": True}
        self.assertEqual(self.api.get(alheia).status_code, 404)
        self.assertEqual(self.api.patch(alheia, {"versao": 0, "marcacoes": [marcacao]}, format="json").status_code, 404)

        for marcacoes in ([{**marcacao, "matricula": self.matricula_externa.pk}], [marcacao, marcacao]):
            resposta = self.api.patch(self.chamada, {"versao": 0, "marcacoes": marcacoes}, format="json")
            self.assertEqual(resposta.status_code, 400, resposta.json())
        sem_situacao = self.api.patch(self.chamada, {
            "versao": 0, "marcacoes": [{"matricula": self.matricula.pk}],
        }, format="json")
        self.assertEqual(sem_situacao.status_code, 400)
        formulario = self.api.patch(
            self.chamada, f"versao=0&marcacoes[0]matricula={self.matricula.pk}",
            content_type="application/x-www-form-urlencoded",
        )
        self.assertEqual(formulario.status_code, 415)
        dia_invalido = reverse("frequencia-chamada", args=[self.vinculo.pk, "2028-03-10"])
        self.assertEqual(self.api.get(dia_invalido).status_code, 400)
        self.assertFalse(Chamada.objects.exists())

    def test_consultas_respeitam_perfil_turma_e_aluno(self) -> None:
        self.api.force_login(self.professor)
        marcacoes = [
            {"matricula": self.matricula.pk, "presente": False},
            {"matricula": self.matricula_colega.pk, "presente": True},
        ]
        self.assertEqual(self.api.patch(self.chamada, {"versao": 0, "marcacoes": marcacoes}, format="json").status_code, 200)
        self.assertEqual(self.api.get(self.por_turma).status_code, 403)
        self.api.force_login(self.aluno)
        resposta = self.api.get(self.faltas, {"aluno": self.colega.pk})
        self.assertIn("no-store", resposta.headers["Cache-Control"])
        [falta] = resposta.json()
        self.assertEqual((falta["turma"], falta["disciplina"], falta["data"]), ("7º A", "História", "2027-03-10"))
        self.assertEqual(self.api.get(self.por_turma).status_code, 403)
        self.assertEqual(self.api.get(self.chamada).status_code, 403)
        self.api.force_login(self.colega)
        self.assertEqual(self.api.get(self.faltas).json(), [])

        for gestor in (self.coordenacao, self.diretoria):
            self.api.force_login(gestor)
            self.assertEqual(self.api.get(self.faltas).status_code, 403)
            linhas = self.api.get(self.por_turma).json()
            self.assertEqual({linha["matricula"]: linha["presente"] for linha in linhas}, {
                self.matricula.pk: False, self.matricula_colega.pk: True,
            })
            outra = reverse("frequencia-da-turma", args=[self.outra_turma.pk])
            self.assertEqual(self.api.get(outra).json(), [])
