from datetime import date
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from atividades.models import Publicacao
from calendario.models import ItemCalendario
from contas.models import Usuario
from escolas.models import AnoLetivo, Bimestre, Disciplina, Escola, Matricula, Turma, VinculoDocente
from frequencia.models import Chamada, Frequencia
from notas.models import Nota


@patch("indicadores.views.data_local_da_publicacao", return_value=date(2027, 4, 1))
class PainelDaDiretoriaTest(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        Escola.objects.create(nome="Escola Giz")
        ano = AnoLetivo.objects.create(ano=2027)
        cls.bimestre1 = Bimestre.objects.create(ano_letivo=ano, numero=1)
        cls.bimestre2 = Bimestre.objects.create(ano_letivo=ano, numero=2)
        cls.turma = Turma.objects.create(ano_letivo=ano, nome="7º A")
        destino = Turma.objects.create(ano_letivo=ano, nome="7º B")
        cls.vazia = Turma.objects.create(ano_letivo=ano, nome="8º A")
        cls.matematica = Disciplina.objects.create(nome="Matemática")
        cls.portugues = Disciplina.objects.create(nome="Português")
        professor = Usuario.objects.create_user(username="prof", perfil=Usuario.Perfil.PROFESSOR)
        for disciplina in (cls.matematica, cls.portugues):
            VinculoDocente.objects.create(professor=professor, turma=cls.turma, disciplina=disciplina)
        cls.usuarios = {
            perfil: Usuario.objects.create_user(username=perfil, perfil=perfil)
            for perfil in (Usuario.Perfil.COORDENACAO, Usuario.Perfil.DIRETORIA, Usuario.Perfil.PROFESSOR,
                           Usuario.Perfil.ALUNO, Usuario.Perfil.RESPONSAVEL)
        }

        def matricular(nome: str, **datas) -> Matricula:
            return Matricula.objects.create(
                aluno=Usuario.objects.create_user(username=nome.lower(), first_name=nome), turma=cls.turma, **datas,
            )

        m = {nome: matricular(nome) for nome in ("Ana", "Beto")}
        m["Caio"] = matricular("Caio", inicio=date(2027, 3, 10))
        m["Davi"] = matricular("Davi", fim=date(2027, 3, 5))
        Matricula.objects.create(aluno=m["Davi"].aluno, turma=destino, inicio=date(2027, 3, 5), transferida_de=m["Davi"])

        def publicar(dia: date, bimestre: Bimestre, notas: dict[str, int]) -> None:
            publicacao = Publicacao.objects.create(
                turma=cls.turma, disciplina=cls.matematica, bimestre=bimestre, titulo="Avaliação", data=dia,
                tipo=Publicacao.Tipo.ATIVIDADE, valor="5.00",
            )
            Publicacao.objects.filter(pk=publicacao.pk).update(publicada_em=dia)
            for nome, valor in notas.items():
                Nota.objects.create(publicacao=publicacao, matricula=m[nome], valor=valor)

        publicar(date(2027, 3, 1), cls.bimestre1, {"Ana": 4, "Beto": 0})
        publicar(date(2027, 3, 25), cls.bimestre2, {"Ana": 5, "Beto": 5, "Caio": 5})
        publicar(date(2027, 4, 10), cls.bimestre2, {})

        def aula(dia: date, marcacoes: dict[str, bool], **extra) -> ItemCalendario:
            item = ItemCalendario.objects.create(
                tipo=ItemCalendario.Tipo.AULA, bimestre=cls.bimestre1, turma=cls.turma,
                disciplina=cls.matematica, data=dia, **extra,
            )
            if marcacoes:
                chamada = Chamada.objects.create(turma=cls.turma, disciplina=cls.matematica, data=dia)
                for nome, presente in marcacoes.items():
                    Frequencia.objects.create(chamada=chamada, matricula=m[nome], presente=presente)
            return item

        aula(date(2027, 3, 2), {"Ana": True, "Beto": False, "Davi": True})
        cancelada = aula(date(2027, 3, 4), {"Ana": True}, cancelada=True)
        aula(date(2027, 3, 11), {}, reposicao_de=cancelada)
        aula(date(2027, 3, 12), {"Ana": True})
        aula(date(2027, 4, 5), {})
        cls.rota = reverse("indicadores-da-turma", args=[cls.turma.pk])

    def setUp(self) -> None:
        self.api = APIClient()
        self.api.force_login(self.usuarios[Usuario.Perfil.DIRETORIA])

    def _consultar(self, **filtros) -> dict:
        resposta = self.api.get(self.rota, filtros)
        self.assertEqual(resposta.status_code, 200, resposta.content)
        return resposta.json()

    def test_somente_diretoria_consulta(self, _hoje) -> None:
        for perfil, usuario in self.usuarios.items():
            if perfil != Usuario.Perfil.DIRETORIA:
                self.api.force_login(usuario)
                self.assertEqual(self.api.get(self.rota).status_code, 403, perfil)
        self.api.logout()
        self.assertEqual(self.api.get(self.rota).status_code, 403)

    def test_desempenho_distingue_zero_de_nota_ausente_e_mostra_as_quantidades(self, _hoje) -> None:
        dados = self._consultar(bimestre=self.bimestre1.pk)
        self.assertEqual(dados["bimestre"], 1)
        matematica, portugues = dados["disciplinas"]
        self.assertEqual(matematica["desempenho"], {
            "notas_lancadas": 2, "notas_esperadas": 3, "cobertura": "66.7",
            "pontos_obtidos": "4.00", "pontos_possiveis": "10.00", "aproveitamento": "40.0", "situacao": "parcial",
        })
        self.assertEqual(portugues["desempenho"]["situacao"], "sem_dados")
        self.assertIsNone(portugues["desempenho"]["aproveitamento"])

        ano = self._consultar()["turma_toda"]["desempenho"]
        self.assertEqual((ano["notas_lancadas"], ano["notas_esperadas"]), (5, 6))
        self.assertEqual((ano["pontos_obtidos"], ano["pontos_possiveis"], ano["aproveitamento"]), ("19.00", "25.00", "76.0"))

    def test_frequencia_usa_marcacoes_registradas_e_respeita_calendario_e_matriculas(self, _hoje) -> None:
        frequencia = self._consultar(bimestre=self.bimestre1.pk)["disciplinas"][0]["frequencia"]
        self.assertEqual(frequencia, {
            "aulas": 3, "marcacoes_registradas": 4, "marcacoes_esperadas": 9, "cobertura": "44.4",
            "presencas": 3, "faltas": 1, "taxa_presenca": "75.0", "situacao": "parcial",
        })
        self.assertEqual(self._consultar(bimestre=self.bimestre2.pk)["turma_toda"]["frequencia"]["situacao"], "sem_dados")

    def test_registro_completo_marca_o_indicador_como_completo(self, _hoje) -> None:
        dados = self._consultar(bimestre=self.bimestre2.pk)["disciplinas"][0]["desempenho"]
        self.assertEqual((dados["notas_lancadas"], dados["notas_esperadas"], dados["situacao"]), (3, 3, "completo"))

    def test_turma_sem_dados(self, _hoje) -> None:
        dados = self.api.get(reverse("indicadores-da-turma", args=[self.vazia.pk])).json()
        self.assertEqual(dados["disciplinas"], [])
        self.assertEqual(dados["turma_toda"]["desempenho"]["situacao"], "sem_dados")
        self.assertIsNone(dados["turma_toda"]["frequencia"]["taxa_presenca"])

    def test_bimestre_de_outro_ano_ou_turma_inexistente_retorna_404(self, _hoje) -> None:
        outro = Bimestre.objects.create(ano_letivo=AnoLetivo.objects.create(ano=2028), numero=1)
        self.assertEqual(self.api.get(self.rota, {"bimestre": outro.pk}).status_code, 404)
        self.assertEqual(self.api.get(self.rota, {"bimestre": "x"}).status_code, 400)
        self.assertEqual(self.api.get(reverse("indicadores-da-turma", args=[9999])).status_code, 404)
