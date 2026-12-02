from datetime import date, datetime, timezone
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from atividades.models import Publicacao
from contas.models import Usuario
from escolas.models import AnoLetivo, Bimestre, Disciplina, Escola, Matricula, Turma, VinculoDocente
from notas.models import Nota
from responsaveis.models import VinculoResponsavel

from .models import EnvioProva, RespostaQuestao

ANTES = datetime(2026, 6, 10, 10, 59, tzinfo=timezone.utc)
DURANTE = datetime(2026, 6, 10, 12, 0, tzinfo=timezone.utc)
DEPOIS = datetime(2026, 6, 10, 13, 1, tzinfo=timezone.utc)


def em(momento: datetime):
    return patch("django.utils.timezone.now", return_value=momento)


class ProvasOnlineTest(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        Escola.objects.create(nome="Escola")
        cls.professor = Usuario.objects.create(username="professor", perfil=Usuario.Perfil.PROFESSOR)
        cls.outro_professor = Usuario.objects.create(username="outro", perfil=Usuario.Perfil.PROFESSOR)
        cls.responsavel = Usuario.objects.create(username="resp", perfil=Usuario.Perfil.RESPONSAVEL)
        cls.aluno = Usuario.objects.create(username="aluno", first_name="Ana", data_nascimento=date(2013, 3, 1))
        cls.colega = Usuario.objects.create(username="colega", first_name="Beto")
        cls.externo = Usuario.objects.create(username="externo")
        ano = AnoLetivo.objects.create(ano=2026)
        bimestre = Bimestre.objects.create(ano_letivo=ano, numero=2)
        cls.turma = Turma.objects.create(ano_letivo=ano, nome="7º A")
        outra_turma = Turma.objects.create(ano_letivo=ano, nome="7º B")
        disciplina = Disciplina.objects.create(nome="Matemática")
        VinculoDocente.objects.create(professor=cls.professor, turma=cls.turma, disciplina=disciplina)
        VinculoDocente.objects.create(professor=cls.outro_professor, turma=outra_turma, disciplina=disciplina)
        cls.matricula = Matricula.objects.create(aluno=cls.aluno, turma=cls.turma)
        cls.matricula_colega = Matricula.objects.create(aluno=cls.colega, turma=cls.turma)
        Matricula.objects.create(aluno=cls.externo, turma=outra_turma)
        cls.publicacao = Publicacao.objects.create(
            turma=cls.turma, disciplina=disciplina, bimestre=bimestre, tipo="prova", titulo="Prova",
            data=date(2026, 6, 10), publicada_em=date(2026, 6, 1), valor="6.00",
        )
        cls.atividade = Publicacao.objects.create(
            turma=cls.turma, disciplina=disciplina, bimestre=bimestre, tipo="atividade", titulo="Lista",
            data=date(2026, 6, 2), publicada_em=date(2026, 6, 1), valor="2.00",
        )

    def setUp(self) -> None:
        self.api = APIClient()
        self.rota = reverse("prova-online", args=[self.publicacao.pk])
        self.minha = reverse("prova-minha", args=[self.publicacao.pk])
        self.prova = {
            "abre_em": "2026-06-10T08:00", "fecha_em": "2026-06-10T10:00",
            "questoes": [{"enunciado": "Quanto é 2 + 2?", "valor": "2.00"}, {"enunciado": "Explique.", "valor": "4.00"}],
        }

    def preparar(self) -> list[int]:
        self.api.force_authenticate(self.professor)
        resposta = self.api.post(self.rota, self.prova, format="json")
        self.assertEqual(resposta.status_code, 200, resposta.json())
        return [questao["id"] for questao in resposta.json()["prova"]["questoes"]]

    def enviar(self, aluno: Usuario, questoes: list[int], textos: tuple[str, str] = ("4", "Porque sim")):
        self.api.force_authenticate(aluno)
        respostas = [{"questao": questao, "texto": texto} for questao, texto in zip(questoes, textos)]
        return self.api.post(self.minha, {"respostas": respostas}, format="json")

    def corrigir(self, envio: int, pontos: tuple[str, str], versao: int | None = None):
        self.api.force_authenticate(self.professor)
        questoes = self.api.get(self.rota).json()
        rota = reverse("prova-correcao", args=[self.publicacao.pk, envio])
        return self.api.patch(rota, {
            "versao": versao or questoes["publicacao"]["versao"],
            "pontos": [{"questao": q["id"], "pontos": p} for q, p in zip(questoes["prova"]["questoes"], pontos)],
        }, format="json")

    def test_preparo_respeita_valor_janela_e_responsavel(self) -> None:
        self.api.force_authenticate(self.professor)
        self.assertIsNone(self.api.get(self.rota).json()["prova"])
        errada = {**self.prova, "questoes": [{"enunciado": "Única", "valor": "5.00"}]}
        resposta = self.api.post(self.rota, errada, format="json")
        self.assertEqual(resposta.status_code, 400)
        self.assertIn("5,00", resposta.json()["questoes"][0])
        invertida = {**self.prova, "fecha_em": "2026-06-10T07:00"}
        self.assertEqual(self.api.post(self.rota, invertida, format="json").status_code, 400)
        atividade = reverse("prova-online", args=[self.atividade.pk])
        self.assertEqual(self.api.post(atividade, self.prova, format="json").status_code, 404)

        criada = self.api.post(self.rota, self.prova, format="json").json()["prova"]
        self.assertEqual(criada["abre_em"], "2026-06-10T08:00:00-03:00")
        self.assertEqual([q["ordem"] for q in criada["questoes"]], [1, 2])
        self.assertTrue(self.api.get(reverse("publicacao-detail", args=[self.publicacao.pk])).json()["aplicada_no_giz"])

        self.api.force_authenticate(self.outro_professor)
        self.assertEqual(self.api.get(self.rota).status_code, 404)
        self.assertEqual(self.api.post(self.rota, self.prova, format="json").status_code, 404)
        for usuario in (self.aluno, self.responsavel):
            self.api.force_authenticate(usuario)
            self.assertEqual(self.api.get(self.rota).status_code, 403)
        self.api.force_authenticate(self.responsavel)
        self.assertEqual(self.api.get(self.minha).status_code, 403)

    def test_aluno_responde_na_janela_com_envio_unico(self) -> None:
        questoes = self.preparar()
        self.api.force_authenticate(self.aluno)
        with em(ANTES):
            fechada = self.api.get(self.minha).json()
            self.assertEqual(fechada["questoes"], [])
            self.assertFalse(fechada["pode_enviar"])
            self.assertEqual(self.enviar(self.aluno, questoes).status_code, 400)
        with em(DURANTE):
            self.assertTrue(self.api.get(self.minha).json()["pode_enviar"])
            self.assertEqual(self.enviar(self.aluno, questoes[:1]).status_code, 400)
            self.assertEqual(self.enviar(self.aluno, [questoes[0], questoes[0]]).status_code, 400)
            primeiro = self.enviar(self.aluno, questoes)
            self.assertEqual(primeiro.status_code, 200, primeiro.json())
            self.assertEqual(primeiro.json()["enviada_em"], "2026-06-10T09:00:00-03:00")
            repetido = self.enviar(self.aluno, questoes)
            self.assertEqual(repetido.json(), primeiro.json())
            self.assertEqual(self.enviar(self.aluno, questoes, ("5", "Outra")).status_code, 400)
            self.assertEqual(EnvioProva.objects.count(), 1)
            self.assertFalse(self.api.get(self.minha).json()["pode_enviar"])

            self.api.force_authenticate(self.colega)
            dados = self.api.get(self.minha).json()
            self.assertIsNone(dados["envio"])
            self.assertTrue(dados["pode_enviar"])
            self.api.force_authenticate(self.externo)
            self.assertEqual(self.api.get(self.minha).status_code, 404)
            self.assertEqual(self.enviar(self.externo, questoes).status_code, 404)
        with em(DEPOIS):
            self.assertEqual(self.enviar(self.colega, questoes).status_code, 400)

        self.api.force_authenticate(self.professor)
        self.assertEqual(self.api.post(self.rota, self.prova, format="json").status_code, 400)
        alteracao = self.api.patch(reverse("publicacao-detail", args=[self.publicacao.pk]), {
            "versao": self.publicacao.versao, "tipo": "atividade", "valor": "1.00",
        }, format="json")
        self.assertEqual(alteracao.status_code, 400)
        exclusao = self.api.delete(reverse("publicacao-detail", args=[self.publicacao.pk]), {
            "versao": self.publicacao.versao,
        }, format="json")
        self.assertEqual(exclusao.status_code, 400)

    def test_correcao_grava_nota_unica_pelo_lancamento(self) -> None:
        questoes = self.preparar()
        with em(DURANTE):
            envio = self.enviar(self.aluno, questoes)
            self.assertEqual(envio.status_code, 200)
        envio_id = EnvioProva.objects.get().pk

        self.assertEqual(self.corrigir(envio_id, ("2.00", "4.50")).status_code, 400)
        self.assertEqual(self.corrigir(envio_id, ("2.00", "1.00"), versao=99).status_code, 409)
        self.assertFalse(Nota.objects.exists())
        self.assertFalse(RespostaQuestao.objects.filter(pontos__isnull=False).exists())
        corrigida = self.corrigir(envio_id, ("2.00", "1.50"))
        self.assertEqual(corrigida.status_code, 200, corrigida.json())
        self.assertEqual(corrigida.json()["envios"][0]["nota"], "3.50")
        self.assertEqual(self.corrigir(envio_id, ("1.00", "1.50")).status_code, 200)
        self.assertEqual(list(Nota.objects.values_list("matricula_id", "valor")), [(self.matricula.pk, 2.5)])
        versao = self.api.get(self.rota).json()["publicacao"]["versao"]
        manual = self.api.patch(reverse("nota-lancamento", args=[self.publicacao.pk]), {
            "versao": versao, "notas": [{"matricula": self.matricula.pk, "valor": "6.00"}],
        }, format="json")
        self.assertEqual(manual.status_code, 400)
        self.assertEqual(self.corrigir(envio_id, ("1.00", "1.50"), versao=versao - 1).status_code, 409)

        self.api.force_authenticate(self.outro_professor)
        rota = reverse("prova-correcao", args=[self.publicacao.pk, envio_id])
        self.assertEqual(self.api.patch(rota, {"versao": 1, "pontos": []}, format="json").status_code, 400)
        self.assertEqual(self.api.patch(rota, {
            "versao": 1, "pontos": [{"questao": questoes[0], "pontos": "0"}],
        }, format="json").status_code, 404)

        self.api.force_authenticate(self.aluno)
        dados = self.api.get(self.minha).json()
        self.assertEqual(dados["nota"], "2.50")
        self.assertEqual([r["pontos"] for r in dados["envio"]["respostas"]], ["1.00", "1.50"])
        self.assertEqual(len(self.api.get(reverse("nota-list")).json()), 1)
        self.api.force_authenticate(self.colega)
        self.assertIsNone(self.api.get(self.minha).json()["envio"])
        self.assertEqual(self.api.get(reverse("nota-list")).json(), [])

        diretoria = Usuario.objects.create(username="dir", perfil=Usuario.Perfil.DIRETORIA)
        VinculoResponsavel.objects.create(
            aluno=self.aluno, responsavel=self.responsavel, comprovacao="filiacao",
            referencia_identidade="RG", referencia_comprovacao="Certidão", conferido_por=diretoria,
        )
        self.api.force_authenticate(self.responsavel)
        dados = self.api.get(reverse("responsaveis-acompanhamento", args=[self.aluno.pk])).json()
        self.assertEqual([nota["valor"] for nota in dados["notas"]], ["2.50"])
        self.assertEqual([linha["nota"] for linha in dados["boletim"]["linhas"]], ["2.50"])
        self.assertNotIn("Porque sim", str(dados))

    def test_edicao_antes_da_abertura_preserva_ids_e_depois_so_muda_o_encerramento(self) -> None:
        with em(ANTES):
            self._editar_antes_da_abertura()
        with em(DURANTE):
            self.api.force_authenticate(self.professor)
            self.prova["questoes"][0]["enunciado"] = "Outra pergunta"
            self.assertEqual(self.api.post(self.rota, self.prova, format="json").status_code, 400)
            self.prova["questoes"][0]["enunciado"] = "A"
            self.prova["fecha_em"] = "2026-06-10T10:30"
            self.assertEqual(self.api.post(self.rota, self.prova, format="json").status_code, 200)

    def _editar_antes_da_abertura(self) -> None:
        questoes = self.preparar()
        self.prova["fecha_em"] = "2026-06-10T10:15"
        self.prova["questoes"][1]["enunciado"] = "Explique melhor."
        self.assertEqual(self.api.post(self.rota, self.prova, format="json").status_code, 200)
        self.prova["questoes"] = [{"enunciado": "Única", "valor": "6.00"}]
        unica = self.api.post(self.rota, self.prova, format="json").json()["prova"]["questoes"]
        self.assertEqual([questao["id"] for questao in unica], questoes[:1])
        self.prova["questoes"] = [{"enunciado": "A", "valor": "3.00"}, {"enunciado": "B", "valor": "3.00"}]
        duas = self.api.post(self.rota, self.prova, format="json").json()["prova"]["questoes"]
        self.assertEqual(duas[0]["id"], questoes[0])

    def test_aluno_com_nota_lancada_nao_envia(self) -> None:
        questoes = self.preparar()
        Nota.objects.create(publicacao=self.publicacao, matricula=self.matricula_colega, valor="3.00")
        with em(DURANTE):
            self.api.force_authenticate(self.colega)
            self.assertFalse(self.api.get(self.minha).json()["pode_enviar"])
            self.assertEqual(self.enviar(self.colega, questoes).status_code, 400)
