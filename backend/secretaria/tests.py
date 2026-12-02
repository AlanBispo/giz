from datetime import date

from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from atividades.models import Publicacao
from contas.models import Usuario
from escolas.models import AnoLetivo, Bimestre, Disciplina, Escola, Matricula, Turma, VinculoDocente
from fechamento.models import Fechamento
from fechamento.services import fechar_turma
from frequencia.models import Chamada, Frequencia
from notas.models import Nota

from .services import resultado_geral


class DocumentosDaSecretariaTest(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.escola = Escola.objects.create(nome="Escola Giz")
        cls.ano = AnoLetivo.objects.create(ano=2027)
        bimestres = [Bimestre.objects.create(ano_letivo=cls.ano, numero=n) for n in (1, 2)]
        cls.turma = Turma.objects.create(ano_letivo=cls.ano, nome="7º A")
        cls.destino = Turma.objects.create(ano_letivo=cls.ano, nome="7º B")
        cls.matematica = Disciplina.objects.create(nome="Matemática")
        professor = Usuario.objects.create_user(username="prof", perfil=Usuario.Perfil.PROFESSOR)
        VinculoDocente.objects.create(professor=professor, turma=cls.turma, disciplina=cls.matematica)
        VinculoDocente.objects.create(professor=professor, turma=cls.destino, disciplina=cls.matematica)
        cls.coordenacao = Usuario.objects.create_user(username="coord", perfil=Usuario.Perfil.COORDENACAO)
        cls.diretoria = Usuario.objects.create_user(username="dir", perfil=Usuario.Perfil.DIRETORIA)
        cls.professor = professor
        cls.responsavel = Usuario.objects.create_user(username="resp", perfil=Usuario.Perfil.RESPONSAVEL)

        cls.alunos = {
            nome: Usuario.objects.create_user(username=nome.lower(), first_name=nome, data_nascimento=date(2014, 5, 2))
            for nome in ("Ana", "Beto", "Caio", "Eva")
        }
        cls.alunos["Caio"].data_nascimento = None
        cls.alunos["Caio"].save()
        cls.matriculas = {nome: Matricula.objects.create(aluno=a, turma=cls.turma) for nome, a in cls.alunos.items()}
        cls.matriculas["Eva"].fim = date(2027, 6, 1)
        cls.matriculas["Eva"].save()
        cls.transferida = Matricula.objects.create(
            aluno=cls.alunos["Eva"], turma=cls.destino, inicio=date(2027, 6, 1), transferida_de=cls.matriculas["Eva"],
        )

        def prova(turma: Turma, bimestre: Bimestre) -> Publicacao:
            return Publicacao.objects.create(
                turma=turma, disciplina=cls.matematica, bimestre=bimestre, titulo="Prova",
                data=date(2027, 3 * bimestre.numero, 1), tipo=Publicacao.Tipo.PROVA, valor="10.00",
            )

        provas = [prova(cls.turma, b) for b in bimestres]
        prova_destino = prova(cls.destino, bimestres[1])
        notas = {"Ana": [6, 7], "Beto": [0, 8], "Caio": [5, None]}
        for nome, valores in notas.items():
            for publicacao, valor in zip(provas, valores):
                if valor is not None:
                    Nota.objects.create(publicacao=publicacao, matricula=cls.matriculas[nome], valor=valor)
        Nota.objects.create(publicacao=provas[0], matricula=cls.matriculas["Eva"], valor=9)
        Nota.objects.create(publicacao=prova_destino, matricula=cls.transferida, valor=9)
        for dia in range(1, 5):
            chamada = Chamada.objects.create(turma=cls.turma, disciplina=cls.matematica, data=date(2027, 3, dia))
            Frequencia.objects.create(chamada=chamada, matricula=cls.matriculas["Ana"], presente=dia != 1)

        cls.ata = reverse("ata-de-resultados", args=[cls.turma.pk])
        cls.ata_destino = reverse("ata-de-resultados", args=[cls.destino.pk])

    def setUp(self) -> None:
        self.api = APIClient()
        self.api.force_login(self.coordenacao)

    def _ficha(self, nome: str, ano: int = 2027):
        return self.api.get(reverse("ficha-individual", args=[self.alunos[nome].pk, ano]))

    def _historico(self, nome: str, **periodo):
        return self.api.get(reverse("historico-escolar", args=[self.alunos[nome].pk]), periodo)

    def _fechar(self) -> None:
        fechar_turma(diretoria=self.diretoria, turma=self.turma)
        fechar_turma(diretoria=self.diretoria, turma=self.destino)

    def test_somente_coordenacao_e_diretoria_emitem_documentos(self) -> None:
        rotas = [
            reverse("ficha-individual", args=[self.alunos["Ana"].pk, 2027]),
            reverse("historico-escolar", args=[self.alunos["Ana"].pk]),
            self.ata,
        ]
        for usuario in (self.alunos["Ana"], self.professor, self.responsavel):
            self.api.force_login(usuario)
            for rota in rotas:
                self.assertEqual(self.api.get(rota).status_code, 403, (usuario.username, rota))
        self.api.logout()
        self.assertEqual(self.api.get(self.ata).status_code, 403)
        for usuario in (self.coordenacao, self.diretoria):
            self.api.force_login(usuario)
            for rota in rotas:
                self.assertEqual(self.api.get(rota).status_code, 200, (usuario.username, rota))

    def test_documentos_indicam_faltantes_sem_presumir_resultado(self) -> None:
        ficha = self._ficha("Ana").json()
        self.assertEqual(ficha["disciplinas"][0]["notas"], [])
        self.assertIsNone(ficha["disciplinas"][0]["nota_final"])
        self.assertIsNone(ficha["disciplinas"][0]["resultado"])
        self.assertIsNone(ficha["resultado_final"])
        self.assertEqual(ficha["faltantes"], ["2027 · Matemática: resultado não fechado. Aguardando o fechamento pela diretoria."])

        ata = self.api.get(self.ata).json()
        caio = next(a for a in ata["alunos"] if a["nome"] == "Caio")
        self.assertEqual(caio["resultados"], [{"disciplina_id": self.matematica.pk, "nota_final": None, "resultado": None}])
        self.assertIsNone(caio["resultado_final"])
        self.assertIn("Caio · 2027 · Matemática: resultado não fechado. Sem nota no 2º bimestre.", ata["faltantes"])

        self.assertIn("Data de nascimento do aluno não cadastrada.", self._historico("Caio").json()["faltantes"])

    def test_ficha_individual_apresenta_os_registros_fechados_do_periodo(self) -> None:
        self._fechar()
        ana = self._ficha("Ana").json()
        disciplina = ana["disciplinas"][0]
        self.assertEqual(ana["faltantes"], [])
        self.assertEqual([n["nota"] for n in disciplina["notas"]], ["6.00", "7.00"])
        self.assertEqual((disciplina["media_anual"], disciplina["recuperacao"]), ("6.5", None))
        self.assertEqual(ana["aluno"]["data_nascimento"], "2014-05-02")
        self.assertEqual((disciplina["nota_final"], disciplina["resultado"]), ("6.5", "aprovado"))
        self.assertEqual((disciplina["aulas"], disciplina["faltas"]), (4, 1))
        self.assertEqual((ana["frequencia"], ana["resultado_final"]), ("75.0", "aprovado"))
        self.assertEqual(ana["bimestres"], [1, 2])

    def test_ficha_do_beto_fica_pendente_sem_recuperacao(self) -> None:
        self._fechar()
        self.assertEqual(
            self._ficha("Beto").json()["faltantes"],
            ["2027 · Matemática: resultado não fechado. Aguardando a recuperação."],
        )

    def test_ficha_sem_matricula_no_ano_ou_de_quem_nao_e_aluno_retorna_404(self) -> None:
        AnoLetivo.objects.create(ano=2026)
        self.assertEqual(self._ficha("Ana", 2026).status_code, 404)
        self.assertEqual(self._ficha("Ana", 2030).status_code, 404)
        rota = reverse("ficha-individual", args=[self.professor.pk, 2027])
        self.assertEqual(self.api.get(rota).status_code, 404)

    def test_ata_identifica_alunos_transferencias_e_resultados_finais(self) -> None:
        self._fechar()
        ata = self.api.get(self.ata).json()
        self.assertEqual([a["nome"] for a in ata["alunos"]], ["Ana", "Beto", "Caio", "Eva"])
        self.assertEqual(ata["disciplinas"], [{"id": self.matematica.pk, "nome": "Matemática"}])
        alunos = {a["nome"]: a for a in ata["alunos"]}
        self.assertEqual(alunos["Ana"]["resultados"][0]["nota_final"], "6.5")
        self.assertEqual(alunos["Ana"]["resultado_final"], "aprovado")
        self.assertEqual(alunos["Eva"]["matricula"]["transferido_para"], "7º B")
        self.assertEqual(alunos["Eva"]["matricula"]["fim"], "2027-06-01")
        self.assertEqual(alunos["Eva"]["resultados"], [])
        self.assertIsNone(alunos["Eva"]["resultado_final"])
        self.assertFalse(any(f.startswith("Eva") for f in ata["faltantes"]))

        destino = self.api.get(self.ata_destino).json()
        eva = destino["alunos"][0]
        self.assertEqual((eva["nome"], eva["matricula"]["transferido_de"]), ("Eva", "7º A"))
        self.assertEqual((eva["resultados"][0]["nota_final"], eva["resultado_final"]), ("9.0", "aprovado"))
        self.assertEqual(destino["faltantes"], [])

    def test_historico_reune_os_anos_e_preserva_as_transferencias(self) -> None:
        self._fechar()
        anterior = AnoLetivo.objects.create(ano=2026)
        Bimestre.objects.create(ano_letivo=anterior, numero=1)
        turma_anterior = Turma.objects.create(ano_letivo=anterior, nome="6º A")
        VinculoDocente.objects.create(professor=self.professor, turma=turma_anterior, disciplina=self.matematica)
        Matricula.objects.create(aluno=self.alunos["Eva"], turma=turma_anterior)

        historico = self._historico("Eva").json()
        self.assertEqual([a["ano"] for a in historico["anos"]], [2026, 2027])
        self.assertEqual(historico["faltantes"], ["2026 · Matemática: resultado não fechado. Sem nota no 1º bimestre."])
        ano = historico["anos"][1]
        self.assertEqual([m["turma"] for m in ano["matriculas"]], ["7º A", "7º B"])
        self.assertEqual(ano["matriculas"][0]["transferido_para"], "7º B")
        self.assertEqual(ano["matriculas"][1]["transferido_de"], "7º A")
        self.assertEqual(ano["disciplinas"][0]["nota_final"], "9.0")
        self.assertEqual(ano["resultado_final"], "aprovado")
        self.assertIsNone(historico["anos"][0]["resultado_final"])
        self.assertEqual(historico["observacao"], "Constam apenas os anos letivos cursados no Giz.")

        recorte = self._historico("Eva", de=2027).json()
        self.assertEqual(([a["ano"] for a in recorte["anos"]], recorte["faltantes"]), ([2027], []))
        self.assertEqual(self._historico("Eva", de=2028, ate=2027).status_code, 400)
        vazio = self._historico("Eva", de=2030).json()
        self.assertEqual(vazio["faltantes"], ["Nenhum ano letivo cursado no Giz no período informado."])

    def test_saida_da_escola_nao_gera_faltante_nem_resultado_presumido(self) -> None:
        self.matriculas["Caio"].fim = date(2027, 5, 1)
        self.matriculas["Caio"].save()
        ficha = self._ficha("Caio").json()
        self.assertEqual(ficha["saida"], "2027-05-01")
        self.assertIsNone(ficha["resultado_final"])
        self.assertEqual(ficha["faltantes"], ["Data de nascimento do aluno não cadastrada."])
        caio = next(a for a in self.api.get(self.ata).json()["alunos"] if a["nome"] == "Caio")
        self.assertIsNone(caio["matricula"]["transferido_para"])
        self.assertEqual(caio["resultados"], [])

    def test_documento_preserva_o_resultado_fechado(self) -> None:
        self._fechar()
        self.escola.media_minima = 9
        self.escola.save()
        Nota.objects.filter(matricula=self.matriculas["Ana"]).update(valor=1)
        self.assertEqual(self._ficha("Ana").json()["disciplinas"][0]["nota_final"], "6.5")
        self.assertEqual(Fechamento.objects.get(aluno=self.alunos["Ana"]).resultado, "aprovado")

    def test_resultado_geral(self) -> None:
        self.assertIsNone(resultado_geral(resultados=[]))
        self.assertIsNone(resultado_geral(resultados=["aprovado", None]))
        self.assertEqual(resultado_geral(resultados=["aprovado", "aprovado_recuperacao"]), "aprovado")
        self.assertEqual(resultado_geral(resultados=["aprovado", "reprovado"]), "reprovado")
        self.assertEqual(
            resultado_geral(resultados=["reprovado", "reprovado_frequencia"]), "reprovado_frequencia",
        )

    def test_escola_nao_cadastrada_retorna_404(self) -> None:
        Escola.objects.all().delete()
        self.assertEqual(self.api.get(self.ata).status_code, 404)
        self.assertEqual(self._ficha("Ana").status_code, 404)
        self.assertEqual(self._historico("Ana").status_code, 404)

    def test_anonimo_nao_acessa_ficha_nem_historico(self) -> None:
        self.api.logout()
        self.assertEqual(self._ficha("Ana").status_code, 403)
        self.assertEqual(self._historico("Ana").status_code, 403)

    def test_turma_sem_disciplinas_indica_faltante(self) -> None:
        vazia = Turma.objects.create(ano_letivo=self.ano, nome="8º A")
        aluno = Usuario.objects.create_user(username="ivo", first_name="Ivo", data_nascimento=date(2013, 1, 1))
        Matricula.objects.create(aluno=aluno, turma=vazia)
        ata = self.api.get(reverse("ata-de-resultados", args=[vazia.pk])).json()
        self.assertEqual(ata["faltantes"], ["Nenhuma disciplina vinculada à turma."])
        ficha = self.api.get(reverse("ficha-individual", args=[aluno.pk, 2027])).json()
        self.assertEqual(ficha["faltantes"], ["2027 · Nenhuma disciplina vinculada à turma do aluno."])
        self.assertIsNone(ficha["resultado_final"])

    def test_disciplina_so_da_turma_de_origem_nao_bloqueia_a_emissao(self) -> None:
        artes = Disciplina.objects.create(nome="Artes")
        VinculoDocente.objects.create(professor=self.professor, turma=self.turma, disciplina=artes)
        self._fechar()
        ficha = self._ficha("Eva").json()
        self.assertEqual(ficha["faltantes"], [])
        self.assertEqual([d["disciplina"] for d in ficha["disciplinas"]], ["Matemática"])
        self.assertEqual(ficha["resultado_final"], "aprovado")
        self.assertIn("2027 · Artes: resultado não fechado. Sem nota no 1º bimestre. Sem nota no 2º bimestre.", self._ficha("Ana").json()["faltantes"])

    def test_ata_ordena_alfabeticamente_com_acentos_e_minusculas(self) -> None:
        for nome in ("Álvaro", "bruna", "Zeca"):
            aluno = Usuario.objects.create_user(username=nome.lower(), first_name=nome)
            Matricula.objects.create(aluno=aluno, turma=self.turma)
        nomes = [a["nome"] for a in self.api.get(self.ata).json()["alunos"]]
        self.assertEqual(nomes, ["Álvaro", "Ana", "Beto", "bruna", "Caio", "Eva", "Zeca"])

    def test_historico_mostra_a_frequencia_uma_vez_por_ano(self) -> None:
        self._fechar()
        ano = self._historico("Ana").json()["anos"][0]
        self.assertEqual(ano["frequencia"], "75.0")
        self.assertNotIn("frequencia", ano["disciplinas"][0])

    def test_matricula_aberta_sem_inicio_nao_vira_saida(self) -> None:
        aluno = Usuario.objects.create_user(username="rui", first_name="Rui", data_nascimento=date(2014, 1, 1))
        Matricula.objects.create(aluno=aluno, turma=self.turma, inicio=date(2027, 2, 1), fim=date(2027, 4, 1))
        Matricula.objects.create(aluno=aluno, turma=self.destino)
        ficha = self.api.get(reverse("ficha-individual", args=[aluno.pk, 2027])).json()
        self.assertIsNone(ficha["saida"])
        self.assertEqual(
            ficha["faltantes"], ["2027 · Matemática: resultado não fechado. Sem nota no 1º bimestre. Sem nota no 2º bimestre."],
        )
        rui = next(a for a in self.api.get(self.ata).json()["alunos"] if a["nome"] == "Rui")
        self.assertEqual(rui["matricula"]["transferido_para"], "7º B")

    def test_duas_matriculas_abertas_exigem_as_disciplinas_das_duas_turmas(self) -> None:
        artes = Disciplina.objects.create(nome="Artes")
        outra = Turma.objects.create(ano_letivo=self.ano, nome="Oficina")
        VinculoDocente.objects.create(professor=self.professor, turma=outra, disciplina=artes)
        Matricula.objects.create(aluno=self.alunos["Ana"], turma=outra)
        self._fechar()
        ficha = self._ficha("Ana").json()
        self.assertEqual([d["disciplina"] for d in ficha["disciplinas"]], ["Artes", "Matemática"])
        self.assertEqual(
            ficha["faltantes"], ["2027 · Artes: resultado não fechado. Sem nota no 1º bimestre. Sem nota no 2º bimestre."],
        )
        self.assertIsNone(ficha["resultado_final"])

    def test_disciplinas_em_ordem_alfabetica_com_acentos(self) -> None:
        for nome in ("Ética", "inglês", "Artes"):
            disciplina = Disciplina.objects.create(nome=nome)
            VinculoDocente.objects.create(professor=self.professor, turma=self.turma, disciplina=disciplina)
        esperado = ["Artes", "Ética", "inglês", "Matemática"]
        self.assertEqual([d["nome"] for d in self.api.get(self.ata).json()["disciplinas"]], esperado)
        self.assertEqual([d["disciplina"] for d in self._ficha("Ana").json()["disciplinas"]], esperado)
        historico = self._historico("Ana").json()["anos"][0]["disciplinas"]
        self.assertEqual([d["disciplina"] for d in historico], esperado)

    def test_ficha_sem_chamada_nao_mostra_zero_aulas(self) -> None:
        disciplina = self._ficha("Beto").json()["disciplinas"][0]
        self.assertEqual((disciplina["aulas"], disciplina["faltas"]), (None, None))
