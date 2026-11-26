from datetime import date, datetime, timezone
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from atividades.models import Publicacao
from contas.models import Usuario
from escolas.models import AnoLetivo, Bimestre, Disciplina, Escola, Matricula, Turma, VinculoDocente
from materiais.models import Material


class TransferenciaTest(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.aluno = Usuario.objects.create(username="aluno", email="aluno@example.com", perfil=Usuario.Perfil.ALUNO)
        cls.professor_a = Usuario.objects.create(username="prof-a", perfil=Usuario.Perfil.PROFESSOR)
        cls.professor_c = Usuario.objects.create(username="prof-c", perfil=Usuario.Perfil.PROFESSOR)
        cls.coordenacao = Usuario.objects.create(username="coord", perfil=Usuario.Perfil.COORDENACAO)
        cls.diretoria = Usuario.objects.create(username="diretoria", perfil=Usuario.Perfil.DIRETORIA)
        Escola.objects.create(nome="Escola")
        ano = AnoLetivo.objects.create(ano=2026)
        cls.bimestre = Bimestre.objects.create(ano_letivo=ano, numero=2)
        cls.turma_a = Turma.objects.create(ano_letivo=ano, nome="7º A")
        cls.turma_c = Turma.objects.create(ano_letivo=ano, nome="7º C")
        ano_seguinte = AnoLetivo.objects.create(ano=2027)
        cls.turma_outro_ano = Turma.objects.create(ano_letivo=ano_seguinte, nome="8º A")
        cls.matematica = Disciplina.objects.create(nome="Matemática")
        cls.vinculo_a = VinculoDocente.objects.create(
            professor=cls.professor_a, turma=cls.turma_a, disciplina=cls.matematica,
        )
        cls.vinculo_c = VinculoDocente.objects.create(
            professor=cls.professor_c, turma=cls.turma_c, disciplina=cls.matematica,
        )
        cls.origem = Matricula.objects.create(aluno=cls.aluno, turma=cls.turma_a)

    def setUp(self) -> None:
        self.api = APIClient()

    def transferir(
        self, *, origem: Matricula, destino: Turma, vigencia: str, status: int = 200,
    ) -> dict:
        resposta = self.api.post(reverse("transferencia"), {
            "origem": origem.pk, "destino": destino.pk, "vigencia": vigencia,
        }, format="json")
        self.assertEqual(resposta.status_code, status, resposta.json())
        return resposta.json()

    def publicacao(self, *, turma: Turma, publicada_em: date | None, tipo: str = "atividade") -> Publicacao:
        return Publicacao.objects.create(
            turma=turma, disciplina=self.matematica, bimestre=self.bimestre,
            titulo="Avaliação", tipo=tipo, valor="5.00", data=date(2026, 5, 12),
            publicada_em=publicada_em,
        )

    def chamada(self, *, vinculo: VinculoDocente, dia: str) -> str:
        return reverse("frequencia-chamada", args=[vinculo.pk, dia])

    def marcar_falta(self, *, chamada: str, matricula: int, status: int = 200) -> None:
        resposta = self.api.patch(chamada, {
            "versao": 0, "marcacoes": [{"matricula": matricula, "presente": False}],
        }, format="json")
        self.assertEqual(resposta.status_code, status, resposta.json())

    def lancar_nota(self, *, publicacao: Publicacao, matricula: int, valor: str) -> None:
        resposta = self.api.patch(reverse("nota-lancamento", args=[publicacao.pk]), {
            "versao": 1, "notas": [{"matricula": matricula, "valor": valor}],
        }, format="json")
        self.assertEqual(resposta.status_code, 200, resposta.json())

    def test_permissoes_e_validacao_da_transferencia(self) -> None:
        for usuario in (self.aluno, self.professor_a):
            self.api.force_authenticate(usuario)
            self.transferir(origem=self.origem, destino=self.turma_c, vigencia="2026-05-15", status=403)
        self.api.force_authenticate(self.coordenacao)
        for destino in (self.turma_a, self.turma_outro_ano):
            self.transferir(origem=self.origem, destino=destino, vigencia="2026-05-15", status=400)
        self.transferir(origem=self.origem, destino=self.turma_c, vigencia="2027-05-15", status=400)
        self.assertEqual(Matricula.objects.count(), 1)

        self.api.force_authenticate(self.diretoria)
        destino = self.transferir(origem=self.origem, destino=self.turma_c, vigencia="2026-05-15")
        self.assertEqual(destino["inicio"], "2026-05-15")
        self.assertEqual(destino["aluno"], self.aluno.pk)
        self.assertEqual(destino["email_aluno"], self.aluno.email)

    def test_matriculas_legadas_paralelas_continuam_validas_sem_sobrepor_o_destino(self) -> None:
        outra = Matricula.objects.create(aluno=self.aluno, turma=self.turma_c)
        turma_b = Turma.objects.create(ano_letivo=self.turma_a.ano_letivo, nome="7º B")
        self.api.force_authenticate(self.coordenacao)
        self.transferir(origem=self.origem, destino=self.turma_c, vigencia="2026-05-15", status=400)
        self.transferir(origem=self.origem, destino=turma_b, vigencia="2026-05-15")
        outra.refresh_from_db()
        self.assertIsNone(outra.inicio)
        self.assertIsNone(outra.fim)

    def test_preserva_chamada_ja_registrada_na_data_proposta_para_a_transferencia(self) -> None:
        chamada = self.chamada(vinculo=self.vinculo_a, dia="2026-05-15")
        self.api.force_authenticate(self.professor_a)
        self.marcar_falta(chamada=chamada, matricula=self.origem.pk)

        self.api.force_authenticate(self.coordenacao)
        self.transferir(origem=self.origem, destino=self.turma_c, vigencia="2026-05-15", status=400)
        self.assertEqual(Matricula.objects.count(), 1)
        self.transferir(origem=self.origem, destino=self.turma_c, vigencia="2026-05-16")

        self.api.force_authenticate(self.professor_a)
        alunos = self.api.get(chamada).json()["alunos"]
        self.assertEqual([(linha["matricula"], linha["presente"]) for linha in alunos], [(self.origem.pk, False)])

    def test_transferencias_sucessivas_preservam_matricula_legada_notas_e_faltas(self) -> None:
        antiga = self.publicacao(turma=self.turma_a, publicada_em=None, tipo="prova")
        nova = self.publicacao(turma=self.turma_c, publicada_em=date(2026, 5, 15), tipo="prova")
        chamada_a = self.chamada(vinculo=self.vinculo_a, dia="2026-05-14")
        chamada_a_na_vigencia = self.chamada(vinculo=self.vinculo_a, dia="2026-05-15")
        chamada_c = self.chamada(vinculo=self.vinculo_c, dia="2026-05-15")
        self.api.force_authenticate(self.professor_a)
        self.marcar_falta(chamada=chamada_a, matricula=self.origem.pk)
        self.lancar_nota(publicacao=antiga, matricula=self.origem.pk, valor="4.00")

        self.api.force_authenticate(self.coordenacao)
        dados = self.transferir(origem=self.origem, destino=self.turma_c, vigencia="2026-05-15")
        destino = Matricula.objects.get(pk=dados["id"])
        self.origem.refresh_from_db()
        self.assertIsNone(self.origem.inicio)
        self.assertEqual(self.origem.fim, date(2026, 5, 15))

        self.api.force_authenticate(self.professor_a)
        antes = self.api.get(chamada_a).json()["alunos"]
        self.assertEqual([(linha["matricula"], linha["presente"]) for linha in antes], [(self.origem.pk, False)])
        self.assertEqual(self.api.get(chamada_a_na_vigencia).json()["alunos"], [])
        self.marcar_falta(chamada=chamada_a_na_vigencia, matricula=self.origem.pk, status=400)

        self.api.force_authenticate(self.professor_c)
        chamada_c_antes = self.chamada(vinculo=self.vinculo_c, dia="2026-05-14")
        self.assertEqual(self.api.get(chamada_c_antes).json()["alunos"], [])
        self.assertEqual([linha["matricula"] for linha in self.api.get(chamada_c).json()["alunos"]], [destino.pk])
        self.marcar_falta(chamada=chamada_c, matricula=destino.pk)
        self.lancar_nota(publicacao=nova, matricula=destino.pk, valor="3.00")

        self.api.force_authenticate(self.coordenacao)
        retorno = self.transferir(origem=destino, destino=self.turma_a, vigencia="2026-05-20")
        repetida = self.transferir(origem=self.origem, destino=self.turma_c, vigencia="2026-05-15")
        self.assertEqual(repetida["id"], destino.pk)
        self.assertNotEqual(retorno["id"], self.origem.pk)
        self.assertEqual(Matricula.objects.count(), 3)

        self.api.force_authenticate(self.professor_a)
        chamada_retorno = self.chamada(vinculo=self.vinculo_a, dia="2026-05-20")
        self.assertEqual([linha["matricula"] for linha in self.api.get(chamada_retorno).json()["alunos"]], [retorno["id"]])
        atividade_retorno = self.publicacao(turma=self.turma_a, publicada_em=date(2026, 5, 20))
        self.lancar_nota(publicacao=atividade_retorno, matricula=retorno["id"], valor="2.00")
        self.api.force_authenticate(self.professor_c)
        chamada_saida = self.chamada(vinculo=self.vinculo_c, dia="2026-05-20")
        self.assertEqual(self.api.get(chamada_saida).json()["alunos"], [])

        self.api.force_authenticate(self.aluno)
        boletim = self.api.get(reverse("meu-boletim")).json()
        self.assertEqual(
            {(linha["turma"], linha["disciplina"], linha["bimestre"], linha["nota"], linha["inicio"], linha["fim"])
             for linha in boletim["linhas"]},
            {
                ("7º A", "Matemática", 2, "4.00", None, "2026-05-15"),
                ("7º C", "Matemática", 2, "3.00", "2026-05-15", "2026-05-20"),
                ("7º A", "Matemática", 2, "2.00", "2026-05-20", None),
            },
        )
        self.assertEqual(
            {(linha["turma"], linha["disciplina"], linha["data"], linha["presente"])
             for linha in boletim["frequencia"]},
            {("7º A", "Matemática", "2026-05-14", False), ("7º C", "Matemática", "2026-05-15", False)},
        )
        faltas = self.api.get(reverse("frequencia-minhas-faltas")).json()
        self.assertEqual(
            {linha["id"] for linha in faltas}, {linha["id"] for linha in boletim["frequencia"]},
        )

    def test_retorno_retroativo_nao_duplica_nota_da_mesma_avaliacao(self) -> None:
        atividade = self.publicacao(turma=self.turma_a, publicada_em=date(2026, 5, 20))
        self.api.force_authenticate(self.professor_a)
        self.lancar_nota(publicacao=atividade, matricula=self.origem.pk, valor="4.00")

        self.api.force_authenticate(self.coordenacao)
        destino = self.transferir(origem=self.origem, destino=self.turma_c, vigencia="2026-05-10")
        retorno = self.transferir(
            origem=Matricula.objects.get(pk=destino["id"]), destino=self.turma_a, vigencia="2026-05-15",
        )

        self.api.force_authenticate(self.professor_a)
        rota = reverse("nota-lancamento", args=[atividade.pk])
        lancamento = self.api.get(rota).json()
        self.assertEqual(
            [(linha["matricula"], linha["valor"]) for linha in lancamento["alunos"]],
            [(self.origem.pk, "4.00")],
        )
        resposta = self.api.patch(rota, {
            "versao": lancamento["publicacao"]["versao"],
            "notas": [{"matricula": retorno["id"], "valor": "3.00"}],
        }, format="json")
        self.assertEqual(resposta.status_code, 400, resposta.json())

        self.api.force_authenticate(self.aluno)
        [linha] = self.api.get(reverse("meu-boletim")).json()["linhas"]
        self.assertEqual((linha["matricula"], linha["nota"]), (self.origem.pk, "4.00"))

    def test_atividades_e_materiais_respeitam_a_data_de_publicacao(self) -> None:
        self.api.force_authenticate(self.diretoria)
        self.transferir(origem=self.origem, destino=self.turma_c, vigencia="2026-05-15")
        self.api.force_authenticate(self.aluno)

        for modelo, campo_data, rota in (
            (Publicacao, "publicada_em", "publicacao"),
            (Material, "publicado_em", "material"),
        ):
            campos = (
                {"bimestre": self.bimestre, "data": date(2026, 5, 12), "tipo": "atividade", "valor": "1.00"}
                if modelo is Publicacao else {"url": "https://example.com/material"}
            )
            visiveis = set()
            for turma, publicada_em, visivel in (
                (self.turma_a, None, True),
                (self.turma_a, date(2026, 5, 14), True),
                (self.turma_a, date(2026, 5, 15), False),
                (self.turma_c, date(2026, 5, 14), False),
                (self.turma_c, date(2026, 5, 15), True),
            ):
                item = modelo.objects.create(
                    turma=turma, disciplina=self.matematica, titulo="Material de estudo",
                    **campos, **{campo_data: publicada_em},
                )
                resposta = self.api.get(reverse(f"{rota}-detail", args=[item.pk]))
                self.assertEqual(resposta.status_code, 200 if visivel else 404, resposta.json())
                if visivel:
                    visiveis.add(item.pk)
            lista = self.api.get(reverse(f"{rota}-list")).json()
            self.assertEqual({item["id"] for item in lista}, visiveis)

    def test_atividade_movida_para_a_origem_depois_da_saida_nao_fica_visivel(self) -> None:
        VinculoDocente.objects.create(
            professor=self.professor_a, turma=self.turma_c, disciplina=self.matematica,
        )
        atividade = self.publicacao(turma=self.turma_c, publicada_em=date(2026, 5, 14))
        self.api.force_authenticate(self.diretoria)
        self.transferir(origem=self.origem, destino=self.turma_c, vigencia="2026-05-15")
        self.api.force_authenticate(self.professor_a)
        caminho = reverse("publicacao-detail", args=[atividade.pk])
        with patch("django.utils.timezone.now", return_value=datetime(2026, 5, 15, 3, tzinfo=timezone.utc)):
            resposta = self.api.patch(caminho, {"turma": self.turma_a.pk, "versao": 1}, format="json")
        self.assertEqual(resposta.status_code, 200, resposta.json())
        self.api.force_authenticate(self.aluno)
        self.assertEqual(self.api.get(caminho).status_code, 404)
