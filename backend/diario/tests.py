from datetime import date

from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from calendario.models import ItemCalendario
from contas.models import Usuario
from escolas.models import AnoLetivo, Bimestre, Disciplina, Matricula, Turma, VinculoDocente
from frequencia.models import Chamada, Frequencia


class DiarioTest(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.professor = Usuario.objects.create(username="prof", perfil=Usuario.Perfil.PROFESSOR)
        cls.gestora = Usuario.objects.create(username="coord", perfil=Usuario.Perfil.COORDENACAO)
        cls.diretoria = Usuario.objects.create(username="dir", perfil=Usuario.Perfil.DIRETORIA)
        cls.aluno = Usuario.objects.create(username="aluno", perfil=Usuario.Perfil.ALUNO)
        ano = AnoLetivo.objects.create(ano=2026)
        bimestre = Bimestre.objects.create(ano_letivo=ano, numero=2)
        turma = Turma.objects.create(ano_letivo=ano, nome="7º A")
        disciplina = Disciplina.objects.create(nome="Matemática")
        cls.matricula = Matricula.objects.create(turma=turma, aluno=cls.aluno)
        cls.vinculo = VinculoDocente.objects.create(turma=turma, disciplina=disciplina, professor=cls.professor)
        cls.aula = ItemCalendario.objects.create(
            tipo="aula", turma=turma, disciplina=disciplina, bimestre=bimestre, data=date(2026, 5, 20),
        )
        cls.outra = ItemCalendario.objects.create(
            tipo="aula", turma=turma, disciplina=Disciplina.objects.create(nome="História"),
            bimestre=bimestre, data=cls.aula.data,
        )

    def test_registro_e_correcao_limitados_ao_vinculo_do_docente(self) -> None:
        api = APIClient()
        api.force_authenticate(self.professor)
        lista = reverse("diario-list")
        [aula] = api.get(lista).json()["results"]
        self.assertEqual((aula["id"], aula["vinculo"], aula["versao"]), (self.aula.pk, self.vinculo.pk, 0))
        dados = {"conteudo": "Frações", "versao": 0}
        self.assertEqual(api.patch(reverse("diario-conteudo", args=[self.outra.pk]), dados, format="json").status_code, 404)
        rota = reverse("diario-conteudo", args=[self.aula.pk])
        criada = api.patch(rota, dados, format="json")
        self.assertEqual(criada.status_code, 200, criada.json())
        self.assertEqual(api.patch(rota, dados, format="json").status_code, 400)
        corrigida = api.patch(rota, {"conteudo": "Soma de frações", "versao": 1}, format="json")
        self.assertEqual((corrigida.json()["conteudo"], corrigida.json()["versao"]), ("Soma de frações", 2))

        api.force_authenticate(self.aluno)
        self.assertEqual(api.get(lista).status_code, 403)
        api.force_authenticate(self.gestora)
        self.assertEqual(api.patch(rota, dados, format="json").status_code, 403)
        self.assertIn("Soma de frações", [item["conteudo"] for item in api.get(lista).json()["results"]])

    def test_chamada_anterior_distingue_falta_de_aula_sem_registro(self) -> None:
        chamada = Chamada.objects.create(turma=self.aula.turma, disciplina=self.aula.disciplina, data=self.aula.data)
        marcacao = Frequencia.objects.create(chamada=chamada, matricula=self.matricula, presente=False)
        api = APIClient()
        api.force_authenticate(self.diretoria)
        rota = reverse("diario-list")
        aulas = {item["id"]: item for item in api.get(rota).json()["results"]}
        self.assertEqual((aulas[self.aula.pk]["tem_chamada"], aulas[self.aula.pk]["tem_faltas"]), (True, True))
        self.assertEqual((aulas[self.outra.pk]["tem_chamada"], aulas[self.outra.pk]["tem_faltas"]), (False, False))
        marcacao.presente = True
        marcacao.save(update_fields=["presente"])
        aulas = {item["id"]: item for item in api.get(rota).json()["results"]}
        self.assertEqual((aulas[self.aula.pk]["tem_chamada"], aulas[self.aula.pk]["tem_faltas"]), (True, False))
        filtrada = api.get(rota, {"disciplina": self.outra.disciplina_id, "de": "2026-05-20"}).json()
        self.assertEqual([item["id"] for item in filtrada["results"]], [self.outra.pk])
        self.assertEqual(api.get(rota, {"de": "2026-05-21", "ate": "2026-05-20"}).status_code, 400)
