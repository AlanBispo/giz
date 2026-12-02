from datetime import date
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from atividades.models import Entrega, Publicacao
from calendario.models import ItemCalendario
from contas.models import Usuario
from escolas.models import AnoLetivo, Bimestre, Disciplina, Escola, Matricula, Turma, VinculoDocente
from frequencia.models import Chamada, Frequencia
from notas.models import Nota

HOJE = date(2027, 3, 20)


@patch("pendencias.views.data_local_da_publicacao", return_value=HOJE)
class PainelDaCoordenacaoTest(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.escola = Escola.objects.create(nome="Escola Giz")
        ano = AnoLetivo.objects.create(ano=2027)
        cls.bimestre = Bimestre.objects.create(ano_letivo=ano, numero=1)
        cls.turma = Turma.objects.create(ano_letivo=ano, nome="7º A")
        cls.outra_turma = Turma.objects.create(ano_letivo=ano, nome="7º B")
        cls.matematica = Disciplina.objects.create(nome="Matemática")
        cls.portugues = Disciplina.objects.create(nome="Português")
        cls.professor = Usuario.objects.create_user(username="prof", first_name="Paula", perfil=Usuario.Perfil.PROFESSOR)
        cls.outro = Usuario.objects.create_user(username="outro", first_name="Otto", perfil=Usuario.Perfil.PROFESSOR)
        VinculoDocente.objects.create(professor=cls.professor, turma=cls.turma, disciplina=cls.matematica)
        VinculoDocente.objects.create(professor=cls.outro, turma=cls.turma, disciplina=cls.portugues)
        cls.coordenacao = Usuario.objects.create_user(username="coord", perfil=Usuario.Perfil.COORDENACAO)
        cls.diretoria = Usuario.objects.create_user(username="dir", perfil=Usuario.Perfil.DIRETORIA)
        cls.aluno = Usuario.objects.create_user(username="aluno", perfil=Usuario.Perfil.ALUNO)
        cls.matriculas = {
            nome: Matricula.objects.create(
                aluno=Usuario.objects.create_user(username=nome.lower(), first_name=nome),
                turma=cls.turma, inicio=inicio,
            )
            for nome, inicio in (("Ana", None), ("Beto", None), ("Caio", date(2027, 3, 10)))
        }

        def aula(dia: int, disciplina: Disciplina = cls.matematica, **extra) -> ItemCalendario:
            return ItemCalendario.objects.create(
                tipo=ItemCalendario.Tipo.AULA, bimestre=cls.bimestre, turma=cls.turma, disciplina=disciplina,
                data=date(2027, 3, dia), **extra,
            )

        cls.ausente = aula(1)
        cls.incompleta = aula(2)
        completa = aula(3)
        cancelada = aula(4, cancelada=True)
        cls.reposicao = aula(11, reposicao_de=cancelada)
        aula(20, disciplina=cls.portugues)
        for item, nomes in ((cls.incompleta, ["Ana"]), (completa, ["Ana", "Beto"])):
            chamada = Chamada.objects.create(turma=cls.turma, disciplina=cls.matematica, data=item.data)
            for nome in nomes:
                Frequencia.objects.create(chamada=chamada, matricula=cls.matriculas[nome], presente=nome != "Beto")

        def publicacao(titulo: str, dia: int, disciplina: Disciplina, tipo: str, **extra) -> Publicacao:
            item = Publicacao.objects.create(
                turma=cls.turma, disciplina=disciplina, bimestre=cls.bimestre, titulo=titulo,
                data=date(2027, 3, dia), tipo=tipo, valor="5.00", **extra,
            )
            Publicacao.objects.filter(pk=item.pk).update(publicada_em=item.data)
            item.refresh_from_db()
            return item

        cls.prova = publicacao("Prova", 1, cls.matematica, Publicacao.Tipo.PROVA)
        cls.no_prazo = publicacao("Lista", 15, cls.matematica, Publicacao.Tipo.ATIVIDADE, prazo_entrega=date(2027, 3, 30))
        completa_com_zero = publicacao("Redação", 5, cls.portugues, Publicacao.Tipo.ATIVIDADE)
        Nota.objects.create(publicacao=cls.prova, matricula=cls.matriculas["Ana"], valor=0)
        Nota.objects.create(publicacao=completa_com_zero, matricula=cls.matriculas["Ana"], valor=0)
        Nota.objects.create(publicacao=completa_com_zero, matricula=cls.matriculas["Beto"], valor=4)
        cls.rota = reverse("painel-da-coordenacao")

    def setUp(self) -> None:
        self.api = APIClient()
        self.api.force_login(self.coordenacao)

    def _painel(self, **filtros) -> dict:
        resposta = self.api.get(self.rota, filtros)
        self.assertEqual(resposta.status_code, 200, resposta.content)
        return resposta.json()

    def test_somente_coordenacao_e_diretoria_consultam(self, _hoje) -> None:
        for usuario in (self.professor, self.aluno):
            self.api.force_login(usuario)
            self.assertEqual(self.api.get(self.rota).status_code, 403)
        self.api.logout()
        self.assertEqual(self.api.get(self.rota).status_code, 403)
        self.api.force_login(self.diretoria)
        self.assertEqual(self.api.get(self.rota).status_code, 200)

    def test_chamadas_passadas_ausentes_ou_incompletas_respeitam_calendario_e_matriculas(self, _hoje) -> None:
        chamadas = self._painel()["chamadas"]
        resumo = [(c["data"], c["situacao"], c["registradas"], c["esperadas"]) for c in chamadas]
        self.assertEqual(resumo, [
            ("2027-03-01", "ausente", 0, 2),
            ("2027-03-02", "incompleta", 1, 2),
            ("2027-03-11", "ausente", 0, 3),
        ])
        self.assertEqual(chamadas[2]["reposicao_de"], "2027-03-04")
        self.assertEqual(chamadas[0]["professores"], ["Paula"])
        self.assertEqual((chamadas[0]["aula_id"], chamadas[0]["turma"]), (self.ausente.pk, "7º A (2027)"))

    def test_aluno_transferido_sai_das_marcacoes_esperadas(self, _hoje) -> None:
        beto = self.matriculas["Beto"]
        beto.fim = date(2027, 3, 2)
        beto.save()
        chamadas = self._painel()["chamadas"]
        self.assertEqual([(c["data"], c["esperadas"]) for c in chamadas], [("2027-03-01", 2), ("2027-03-11", 2)])

    def test_nota_so_atrasa_depois_do_prazo_e_zero_conta_como_registrada(self, _hoje) -> None:
        painel = self._painel()
        self.assertEqual(painel["dias_lancamento_notas"], 7)
        notas = painel["notas"]
        self.assertEqual([n["titulo"] for n in notas], ["Prova"])
        self.assertEqual((notas[0]["lancadas"], notas[0]["esperadas"]), (1, 2))
        self.assertEqual(notas[0]["prazo_lancamento"], "2027-03-08")
        self.assertEqual(notas[0]["professores"], ["Paula"])

        self.escola.dias_lancamento_notas = 30
        self.escola.save()
        self.assertEqual(self._painel()["notas"], [])
        self.escola.dias_lancamento_notas = 4
        self.escola.save()
        self.assertEqual([n["titulo"] for n in self._painel()["notas"]], ["Prova"])

    def test_prazo_vence_no_dia_seguinte_e_conta_da_publicacao_retroativa(self, hoje) -> None:
        hoje.return_value = date(2027, 3, 8)
        self.assertEqual(self._painel()["notas"], [])
        hoje.return_value = date(2027, 3, 9)
        self.assertEqual([n["titulo"] for n in self._painel()["notas"]], ["Prova"])
        Publicacao.objects.filter(pk=self.prova.pk).update(publicada_em=date(2027, 3, 5))
        self.assertEqual(self._painel()["notas"], [])

    def test_atividade_com_entrega_so_espera_nota_de_quem_entregou(self, _hoje) -> None:
        self.escola.dias_lancamento_notas = 4
        self.escola.save()
        Entrega.objects.create(publicacao=self.no_prazo, matricula=self.matriculas["Ana"], resposta="Feito")
        notas = self._painel()["notas"]
        self.assertEqual([(n["titulo"], n["lancadas"], n["esperadas"]) for n in notas], [("Prova", 1, 2), ("Lista", 0, 1)])
        Nota.objects.create(publicacao=self.no_prazo, matricula=self.matriculas["Ana"], valor=0)
        self.assertEqual([n["titulo"] for n in self._painel()["notas"]], ["Prova"])

    def test_painel_mostra_o_ano_corrente_por_padrao(self, hoje) -> None:
        hoje.return_value = date(2028, 2, 1)
        painel = self._painel()
        self.assertEqual((painel["de"], painel["chamadas"], painel["notas"]), ("2028-01-01", [], []))
        self.assertEqual(len(self._painel(de="2027-01-01")["chamadas"]), 4)
        self.assertEqual(len(self._painel(ate="2027-12-31")["notas"]), 1)

    def test_numero_de_consultas_nao_cresce_com_as_pendencias(self, _hoje) -> None:
        self._painel()
        with self.assertNumQueries(7):
            self._painel()
        for dia in (5, 6, 7):
            Publicacao.objects.create(
                turma=self.turma, disciplina=self.portugues, bimestre=self.bimestre, titulo=f"Tarefa {dia}",
                data=date(2027, 3, dia), tipo=Publicacao.Tipo.ATIVIDADE, valor="1.00",
            )
            ItemCalendario.objects.create(
                tipo=ItemCalendario.Tipo.AULA, bimestre=self.bimestre, turma=self.turma,
                disciplina=self.portugues, data=date(2027, 3, dia),
            )
        with self.assertNumQueries(7):
            self.assertEqual(len(self._painel()["notas"]), 4)

    def test_pendencia_sai_do_painel_depois_do_registro(self, _hoje) -> None:
        chamada = Chamada.objects.create(turma=self.turma, disciplina=self.matematica, data=self.ausente.data)
        for nome in ("Ana", "Beto"):
            Frequencia.objects.create(chamada=chamada, matricula=self.matriculas[nome], presente=True)
        Nota.objects.create(publicacao=self.prova, matricula=self.matriculas["Beto"], valor=3)
        painel = self._painel()
        self.assertNotIn(self.ausente.pk, [c["aula_id"] for c in painel["chamadas"]])
        self.assertEqual(painel["notas"], [])

    def test_filtros_por_turma_disciplina_professor_e_periodo(self, _hoje) -> None:
        self.assertEqual(self._painel(professor=self.outro.pk), {
            "hoje": "2027-03-20", "de": "2027-01-01", "dias_lancamento_notas": 7, "chamadas": [], "notas": [],
        })
        self.assertEqual(len(self._painel(professor=self.professor.pk)["chamadas"]), 3)
        self.assertEqual(self._painel(turma=self.outra_turma.pk)["chamadas"], [])
        self.assertEqual(self._painel(disciplina=self.portugues.pk)["notas"], [])
        periodo = self._painel(de="2027-03-02", ate="2027-03-10")
        self.assertEqual([c["data"] for c in periodo["chamadas"]], ["2027-03-02"])
        self.assertEqual(periodo["notas"], [])
        self.assertEqual(self.api.get(self.rota, {"de": "2027-03-10", "ate": "2027-03-01"}).status_code, 400)
        self.assertEqual(self.api.get(self.rota, {"turma": "x"}).status_code, 400)

    def test_so_data_final_nao_aplica_o_ano_corrente(self, _hoje) -> None:
        painel = self._painel(ate="2027-03-02")
        self.assertIsNone(painel["de"])
        self.assertEqual([c["data"] for c in painel["chamadas"]], ["2027-03-01", "2027-03-02"])

    def test_marcacao_de_matricula_encerrada_nao_completa_a_chamada(self, _hoje) -> None:
        beto = self.matriculas["Beto"]
        beto.fim = date(2027, 3, 3)
        beto.save()
        Matricula.objects.create(aluno=beto.aluno, turma=self.turma, inicio=date(2027, 3, 3), transferida_de=beto)
        chamada = Chamada.objects.get(data=date(2027, 3, 3))
        self.assertEqual(chamada.frequencia_set.count(), 2)
        Frequencia.objects.filter(chamada=chamada, matricula=beto).delete()
        Frequencia.objects.create(chamada=chamada, matricula=beto, presente=True)
        item = next(c for c in self._painel()["chamadas"] if c["data"] == "2027-03-03")
        self.assertEqual((item["registradas"], item["esperadas"], item["situacao"]), (1, 2, "incompleta"))

    def test_matricula_sem_inicio_vale_desde_o_comeco_do_ano(self, _hoje) -> None:
        Matricula.objects.create(aluno=Usuario.objects.create_user(username="davi"), turma=self.turma)
        chamadas = self._painel()["chamadas"]
        self.assertEqual([(c["data"], c["esperadas"]) for c in chamadas][:2], [("2027-03-01", 3), ("2027-03-02", 3)])
        self.assertIn("2027-03-03", [c["data"] for c in chamadas])

    def test_escola_nao_cadastrada_retorna_404(self, _hoje) -> None:
        Escola.objects.all().delete()
        self.assertEqual(self.api.get(self.rota).status_code, 404)
