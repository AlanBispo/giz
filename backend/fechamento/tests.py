from datetime import date

from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from atividades.models import Publicacao
from contas.models import Usuario
from escolas.models import AnoLetivo, Bimestre, Disciplina, Escola, Matricula, Turma, VinculoDocente
from frequencia.models import Chamada, Frequencia
from notas.models import Nota
from responsaveis.models import Area, VinculoResponsavel

from .models import Fechamento


class ResultadoAnualTest(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.escola = Escola.objects.create(nome="Escola Giz")
        ano = AnoLetivo.objects.create(ano=2027)
        bimestres = [Bimestre.objects.create(ano_letivo=ano, numero=numero) for numero in range(1, 5)]
        cls.turma = Turma.objects.create(ano_letivo=ano, nome="7º A")
        destino = Turma.objects.create(ano_letivo=ano, nome="7º B")
        cls.matematica = Disciplina.objects.create(nome="Matemática")
        cls.professor = Usuario.objects.create_user(username="prof", perfil=Usuario.Perfil.PROFESSOR)
        cls.outro_professor = Usuario.objects.create_user(username="outro", perfil=Usuario.Perfil.PROFESSOR)
        cls.coordenacao = Usuario.objects.create_user(username="coord", perfil=Usuario.Perfil.COORDENACAO)
        cls.diretoria = Usuario.objects.create_user(username="dir", perfil=Usuario.Perfil.DIRETORIA)
        cls.responsavel = Usuario.objects.create_user(username="resp", perfil=Usuario.Perfil.RESPONSAVEL)
        vinculo = VinculoDocente.objects.create(professor=cls.professor, turma=cls.turma, disciplina=cls.matematica)
        VinculoDocente.objects.create(professor=cls.outro_professor, turma=destino, disciplina=cls.matematica)

        cls.alunos = {}
        for nome in ("Ana", "Beto", "Caio", "Dani", "Eva"):
            cls.alunos[nome] = Usuario.objects.create_user(
                username=nome.lower(), first_name=nome, data_nascimento=date(2015, 1, 1),
            )
        cls.matriculas = {
            nome: Matricula.objects.create(aluno=aluno, turma=cls.turma) for nome, aluno in cls.alunos.items()
        }
        cls.matriculas["Eva"].fim = date(2027, 7, 1)
        cls.matriculas["Eva"].save()
        transferida = Matricula.objects.create(
            aluno=cls.alunos["Eva"], turma=destino, inicio=date(2027, 7, 1), transferida_de=cls.matriculas["Eva"],
        )

        def prova(turma: Turma, bimestre: Bimestre) -> Publicacao:
            return Publicacao.objects.create(
                turma=turma, disciplina=cls.matematica, bimestre=bimestre, titulo="Prova",
                data=date(2027, 2 * bimestre.numero, 1), tipo=Publicacao.Tipo.PROVA, valor="10.00",
            )

        cls.provas = [prova(cls.turma, bimestre) for bimestre in bimestres]
        provas_destino = [prova(destino, bimestre) for bimestre in bimestres[2:]]
        notas = {"Ana": [6, 4, 7, 5], "Beto": [4, 3, 5, 4], "Caio": [6, 0, 7, None], "Dani": [8, 7, 9, 8]}
        for nome, valores in notas.items():
            Nota.objects.bulk_create([
                Nota(publicacao=publicacao, matricula=cls.matriculas[nome], valor=valor)
                for publicacao, valor in zip(cls.provas, valores) if valor is not None
            ])
        Nota.objects.bulk_create([
            Nota(publicacao=cls.provas[0], matricula=cls.matriculas["Eva"], valor=5),
            Nota(publicacao=cls.provas[1], matricula=cls.matriculas["Eva"], valor=6),
            Nota(publicacao=provas_destino[0], matricula=transferida, valor=7),
            Nota(publicacao=provas_destino[1], matricula=transferida, valor=8),
        ])
        for dia in range(1, 11):
            chamada = Chamada.objects.create(turma=cls.turma, disciplina=cls.matematica, data=date(2027, 3, dia))
            Frequencia.objects.create(chamada=chamada, matricula=cls.matriculas["Dani"], presente=dia <= 7)
            Frequencia.objects.create(chamada=chamada, matricula=cls.matriculas["Ana"], presente=True)

        cls.apuracao = reverse("resultado-anual-da-turma", args=[cls.turma.pk])
        cls.fechar = reverse("resultado-anual-fechar", args=[cls.turma.pk])
        cls.recuperacao = reverse("resultado-anual-recuperacao", args=[vinculo.pk])

    def setUp(self) -> None:
        self.api = APIClient()

    def _por_aluno(self, resposta) -> dict:
        self.assertEqual(resposta.status_code, 200, resposta.content)
        return {item["aluno"]: item for item in resposta.json()}

    def _apurar(self) -> dict:
        self.api.force_login(self.coordenacao)
        return self._por_aluno(self.api.get(self.apuracao))

    def _recuperar(self, aluno: str, nota: str):
        self.api.force_login(self.professor)
        return self.api.post(self.recuperacao, {"aluno": self.alunos[aluno].pk, "nota": nota}, format="json")

    def test_apuracao_aplica_a_regra_e_distingue_zero_de_nota_ausente(self) -> None:
        itens = self._apurar()
        self.assertEqual((itens["Ana"]["media_anual"], itens["Ana"]["resultado"]), ("5.5", "aprovado"))
        self.assertEqual(itens["Ana"]["frequencia"], "100.0")
        self.assertEqual((itens["Beto"]["media_anual"], itens["Beto"]["resultado"]), ("4.0", "pendente"))
        self.assertEqual(itens["Beto"]["pendencias"], ["Aguardando a recuperação."])
        self.assertEqual([nome for nome, item in itens.items() if item["recuperavel"]], ["Beto"])
        self.assertEqual([n["nota"] for n in itens["Caio"]["notas"]], ["6.00", "0.00", "7.00", None])
        self.assertEqual(itens["Caio"]["resultado"], "pendente")
        self.assertEqual(itens["Caio"]["pendencias"], ["Sem nota no 4º bimestre."])
        self.assertIsNone(itens["Caio"]["media_anual"])
        self.assertEqual((itens["Dani"]["media_anual"], itens["Dani"]["frequencia"]), ("8.0", "70.0"))
        self.assertEqual(itens["Dani"]["resultado"], "reprovado_frequencia")
        self.assertEqual((itens["Eva"]["media_anual"], itens["Eva"]["resultado"]), ("6.5", "aprovado"))

    def test_media_arredonda_cinco_centesimos_para_cima(self) -> None:
        Nota.objects.filter(publicacao=self.provas[3], matricula=self.matriculas["Ana"]).update(valor="4.80")
        self.assertEqual(self._apurar()["Ana"]["media_anual"], "5.5")

    def test_notas_do_mesmo_bimestre_em_duas_turmas_ficam_pendentes(self) -> None:
        Nota.objects.create(publicacao=self.provas[2], matricula=self.matriculas["Eva"], valor=9)
        eva = self._apurar()["Eva"]
        self.assertEqual(eva["resultado"], "pendente")
        self.assertEqual(eva["pendencias"], ["Notas em mais de uma turma no 3º bimestre."])
        self.assertEqual([n["nota"] for n in eva["notas"]], ["5.00", "6.00", None, "8.00"])

    def test_professor_registra_recuperacao_somente_no_proprio_vinculo(self) -> None:
        self.api.force_login(self.alunos["Beto"])
        self.assertEqual(self.api.post(self.recuperacao, {"aluno": self.alunos["Beto"].pk, "nota": "7"}).status_code, 403)
        self.api.force_login(self.outro_professor)
        self.assertEqual(self.api.get(self.recuperacao).status_code, 404)
        self.assertEqual(
            self.api.post(self.recuperacao, {"aluno": self.alunos["Beto"].pk, "nota": "7"}, format="json").status_code,
            404,
        )

        self.api.force_login(self.professor)
        self.assertEqual(sorted(i["aluno"] for i in self.api.get(self.recuperacao).json()), ["Ana", "Beto", "Caio", "Dani"])
        self.assertEqual(self._recuperar("Eva", "7").status_code, 404)
        self.assertEqual(self._recuperar("Ana", "7").status_code, 400)
        self.assertEqual(self._recuperar("Caio", "7").status_code, 400)
        self.assertEqual(self._recuperar("Dani", "7").status_code, 400)
        self.assertEqual(self._recuperar("Beto", "10.5").status_code, 400)
        reprovado = self._recuperar("Beto", "3").json()
        self.assertEqual((reprovado["nota_final"], reprovado["resultado"]), ("4.0", "reprovado"))
        aprovado = self._recuperar("Beto", "7").json()
        self.assertEqual((aprovado["recuperacao"], aprovado["nota_final"]), ("7.00", "5.5"))
        self.assertEqual(aprovado["resultado"], "aprovado_recuperacao")

    def test_recuperacao_nao_aplicada_nao_entra_no_resultado(self) -> None:
        self._recuperar("Beto", "7")
        self.escola.media_minima = 4
        self.escola.save()
        beto = self._apurar()["Beto"]
        self.assertEqual((beto["recuperacao"], beto["nota_final"], beto["resultado"]), (None, "4.0", "aprovado"))

    def test_fechamento_registra_a_regra_preserva_o_resultado_e_nao_duplica(self) -> None:
        self.api.force_login(self.coordenacao)
        self.assertEqual(self.api.post(self.fechar).status_code, 403)
        self.api.force_login(self.diretoria)
        self._por_aluno(self.api.post(self.fechar))
        itens = self._por_aluno(self.api.post(self.fechar))
        self.assertEqual(
            sorted(Fechamento.objects.values_list("aluno__first_name", flat=True)), ["Ana", "Dani", "Eva"],
        )
        self.assertIsNone(itens["Beto"]["fechado_em"])
        self.assertIsNone(itens["Caio"]["fechado_em"])
        self.assertEqual(itens["Ana"]["fechado_por"], "dir")
        self.assertEqual(itens["Ana"]["regra"]["media_minima"], "5.00")

        self.assertEqual(self._recuperar("Beto", "7").status_code, 200)
        self.api.force_login(self.diretoria)
        self.assertEqual(self._por_aluno(self.api.post(self.fechar))["Beto"]["resultado"], "aprovado_recuperacao")
        self.assertEqual(Fechamento.objects.get(aluno=self.alunos["Beto"]).recuperacao, 7)

        self.escola.media_minima = 6
        self.escola.save()
        itens = self._apurar()
        self.assertEqual((itens["Ana"]["nota_final"], itens["Ana"]["resultado"]), ("5.5", "aprovado"))
        self.assertEqual([n["nota"] for n in itens["Ana"]["notas"]], ["6.00", "4.00", "7.00", "5.00"])
        self.assertEqual(self._recuperar("Beto", "9").status_code, 400)

    def test_aluno_e_responsavel_consultam_somente_o_proprio_resultado(self) -> None:
        meu = reverse("resultado-anual-meu")
        self.api.force_login(self.professor)
        self.assertEqual(self.api.get(meu).status_code, 403)
        self.assertEqual(self.api.get(self.apuracao).status_code, 403)
        self.api.force_login(self.alunos["Eva"])
        itens = self.api.get(meu).json()
        self.assertEqual([(i["aluno"], i["disciplina"], i["media_anual"]) for i in itens], [("Eva", "Matemática", "6.5")])

        vinculo = VinculoResponsavel.objects.create(
            aluno=self.alunos["Dani"], responsavel=self.responsavel, comprovacao="filiacao",
            referencia_identidade="RG", referencia_comprovacao="Certidão", conferido_por=self.diretoria,
        )
        acompanhamento = reverse("responsaveis-acompanhamento", args=[self.alunos["Dani"].pk])
        self.api.force_login(self.responsavel)
        resultado = self.api.get(acompanhamento).json()["resultado_anual"]
        self.assertEqual([(i["aluno"], i["resultado"]) for i in resultado], [("Dani", "reprovado_frequencia")])
        for bloqueio in (Area.BOLETIM, Area.FREQUENCIA):
            vinculo.bloqueios = [bloqueio]
            vinculo.save()
            self.assertNotIn("resultado_anual", self.api.get(acompanhamento).json())
