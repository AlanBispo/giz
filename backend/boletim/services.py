from contas.models import Usuario
from escolas.models import Escola, Turma
from frequencia.selectors import frequencia_do_aluno

from .selectors import totais_por_bimestre, turmas_do_aluno


def consultar_boletim(*, usuario: Usuario, turma: Turma | None = None) -> dict:
    escola = Escola.objects.get()
    media_minima = escola.media_minima
    linhas = []
    for total in totais_por_bimestre(usuario=usuario, turma=turma):
        nome = f"{total['primeiro_nome']} {total['sobrenome']}".strip()
        linhas.append({
            **total,
            "aluno": nome or total["usuario"],
            "situacao": "aprovado" if total["nota"] >= media_minima else "abaixo_da_media",
        })
    boletim = {"escola": escola.nome, "media_minima": media_minima, "linhas": linhas}
    if turma is None:
        boletim["aluno"] = usuario.nome_de_exibicao
        boletim["turmas"] = turmas_do_aluno(aluno=usuario)
        boletim["frequencia"] = frequencia_do_aluno(aluno=usuario)
    return boletim
