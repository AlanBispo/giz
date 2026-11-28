from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from contas.models import Usuario
from escolas.models import AnoLetivo, Disciplina, Matricula, Turma, VinculoDocente

from .models import Material


class MateriaisTest(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        ano = AnoLetivo.objects.create(ano=2027)
        cls.turma = Turma.objects.create(ano_letivo=ano, nome="7º A")
        cls.outra_turma = Turma.objects.create(ano_letivo=ano, nome="7º B")
        cls.disciplina = Disciplina.objects.create(nome="História")
        cls.outra_disciplina = Disciplina.objects.create(nome="Matemática")
        cls.professor = Usuario.objects.create_user(username="professor", perfil=Usuario.Perfil.PROFESSOR)
        cls.outro_professor = Usuario.objects.create_user(username="outro", perfil=Usuario.Perfil.PROFESSOR)
        cls.aluno = Usuario.objects.create_user(username="aluno")
        cls.coordenacao = Usuario.objects.create_user(username="coord", perfil=Usuario.Perfil.COORDENACAO)
        VinculoDocente.objects.create(professor=cls.professor, turma=cls.turma, disciplina=cls.disciplina)
        VinculoDocente.objects.create(professor=cls.outro_professor, turma=cls.outra_turma, disciplina=cls.disciplina)
        Matricula.objects.create(aluno=cls.aluno, turma=cls.turma)
        cls.material_externo = Material.objects.create(
            turma=cls.outra_turma, disciplina=cls.disciplina, titulo="Outro material", url="http://example.test/a",
        )

    def setUp(self) -> None:
        self.api = APIClient()
        self.lista = reverse("material-list")
        self.entrada = {
            "turma": self.turma.pk, "disciplina": self.disciplina.pk,
            "titulo": "Leitura", "url": "https://example.test/leitura",
        }

    def test_professor_publica_e_edita_links_no_proprio_vinculo(self) -> None:
        self.api.force_login(self.professor)
        campos = self.api.options(self.lista).json()["actions"]["POST"]
        self.assertTrue(campos["turma"]["required"])
        self.assertTrue(campos["disciplina"]["required"])
        for url in (
            "javascript:alert(1)", "ftp://example.test/leitura",
            "https://example.test:65536/leitura", "https://a\u200d.test/leitura",
        ):
            resposta = self.api.post(self.lista, {**self.entrada, "url": url}, format="json")
            self.assertEqual(resposta.status_code, 400)
        for destino in ({"turma": self.outra_turma.pk}, {"disciplina": self.outra_disciplina.pk}):
            resposta = self.api.post(self.lista, {**self.entrada, **destino}, format="json")
            self.assertEqual(resposta.status_code, 400)

        publicada = self.api.post(self.lista, self.entrada, format="json")
        self.assertEqual(publicada.status_code, 201, publicada.json())
        item = publicada.json()
        self.assertEqual(item["descricao"], "")
        detalhe = reverse("material-detail", args=[item["id"]])
        atualizada = self.api.patch(detalhe, {
            "versao": item["versao"], "titulo": "Leitura revisada",
            "descricao": "Capítulo 2", "url": "http://intranet/revisada",
        }, format="json")
        self.assertEqual(atualizada.status_code, 200, atualizada.json())
        self.assertEqual(atualizada.json()["url"], "http://intranet/revisada")
        antiga = self.api.patch(detalhe, {"versao": item["versao"], "titulo": "Versão antiga"}, format="json")
        self.assertEqual(antiga.status_code, 409)
        self.assertEqual(self.api.get(detalhe).json()["titulo"], "Leitura revisada")
        externa = reverse("material-detail", args=[self.material_externo.pk])
        self.assertEqual(self.api.get(externa).status_code, 404)
        self.assertEqual(self.api.patch(externa, {"versao": 1, "titulo": "Alterado"}, format="json").status_code, 404)

    def test_aluno_consulta_somente_materiais_das_proprias_turmas(self) -> None:
        material = Material.objects.create(
            turma=self.turma, disciplina=self.outra_disciplina, titulo="Material da turma", url="http://example.test/b",
        )
        detalhe = reverse("material-detail", args=[material.pk])
        self.assertEqual(self.api.get(self.lista).status_code, 403)
        self.api.force_login(self.coordenacao)
        self.assertEqual(self.api.get(self.lista).status_code, 403)
        self.api.force_login(self.aluno)
        resposta = self.api.get(self.lista, {"turma": self.outra_turma.pk})
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("no-store", resposta.headers["Cache-Control"])
        self.assertEqual([item["id"] for item in resposta.json()], [material.pk])
        self.assertEqual(self.api.get(detalhe).status_code, 200)
        self.assertEqual(self.api.get(reverse("material-detail", args=[self.material_externo.pk])).status_code, 404)
        self.assertEqual(self.api.post(self.lista, self.entrada, format="json").status_code, 403)
        self.assertEqual(self.api.patch(detalhe, {"versao": 1, "titulo": "Alterado"}, format="json").status_code, 403)
