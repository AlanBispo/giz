import { useRef, useState } from 'react'

import type { DadosBoletimIndividual, LinhaBoletim } from '../lib/boletim'

import './boletim-individual.css'

const dataFormatada = (valor: string) => valor.split('-').reverse().join('/')
const notaFormatada = (valor: string | null) => valor?.replace('.', ',') ?? '—'

export function TabelaBoletim({ linhas, daTurma = false }: { linhas: LinhaBoletim[]; daTurma?: boolean }) {
  if (linhas.length === 0) return <p>Nenhuma nota lançada.</p>
  return (
    <div className="tabela-boletim">
      <table aria-label={daTurma ? 'Boletim da turma selecionada' : 'Notas do boletim individual'}>
        <thead>
          <tr>
            <th scope="col">{daTurma ? 'Aluno' : 'Turma'}</th>
            <th scope="col">Disciplina</th>
            <th scope="col">Bimestre</th>
            <th scope="col">Atividades</th>
            <th scope="col">Prova</th>
            <th scope="col">Nota</th>
            <th scope="col">Situação</th>
          </tr>
        </thead>
        <tbody>
          {linhas.map((linha) => (
            <tr key={JSON.stringify([linha.matricula, linha.ano, linha.disciplina, linha.bimestre])}>
              <th scope="row">
                {daTurma ? <>{linha.aluno}<small>Matrícula {linha.matricula}</small></>
                  : <>{linha.turma}<small>{linha.ano}</small>
                    {linha.inicio && <small>Desde {dataFormatada(linha.inicio)}</small>}
                    {linha.fim && <small>Antes de {dataFormatada(linha.fim)}</small>}
                  </>}
              </th>
              <td>{linha.disciplina}</td>
              <td>{linha.bimestre}º</td>
              <td>{notaFormatada(linha.atividades)}</td>
              <td>{notaFormatada(linha.prova)}</td>
              <td>{notaFormatada(linha.nota)}</td>
              <td>{linha.situacao === 'aprovado' ? 'Aprovado' : 'Abaixo da média'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function BoletimIndividual({ boletim, confirmarAcesso }: {
  boletim: DadosBoletimIndividual
  confirmarAcesso?: () => Promise<boolean>
}) {
  const documento = useRef<HTMLElement>(null)
  const [verificando, verificar] = useState(false)
  const [falha, sinalizarFalha] = useState(false)

  async function imprimir() {
    sinalizarFalha(false)
    if (!confirmarAcesso) {
      window.print()
      return
    }
    verificar(true)
    try {
      if (await confirmarAcesso() && documento.current?.isConnected) window.print()
      else sinalizarFalha(true)
    } catch {
      sinalizarFalha(true)
    } finally {
      verificar(false)
    }
  }

  return (
    <section>
      <button type="button" disabled={verificando} onClick={() => void imprimir()}>
        {verificando ? 'Verificando acesso…' : 'Imprimir boletim'}
      </button>
      {falha && <p role="alert">Atualize a consulta e confira o boletim antes de imprimir.</p>}
      <article ref={documento} className="boletim-impressao" aria-label="Boletim escolar individual">
        <header className="cabecalho-boletim">
          <h2>Boletim escolar</h2>
          <p><strong>{boletim.escola}</strong></p>
          <p>Aluno <strong>{boletim.aluno}</strong></p>
          {boletim.turmas.length > 0 && <p>Turmas e anos letivos{' '}
            {boletim.turmas.map(({ nome, ano }) => `${nome} (${ano})`).join(' · ')}
          </p>}
          <p>Média mínima da escola <strong>{notaFormatada(boletim.media_minima)}</strong></p>
        </header>
        <TabelaBoletim linhas={boletim.linhas} />
        {boletim.frequencia && <FrequenciaBoletim frequencia={boletim.frequencia} />}
      </article>
    </section>
  )
}

function FrequenciaBoletim({ frequencia }: { frequencia: NonNullable<DadosBoletimIndividual['frequencia']> }) {
  return (
    <section aria-labelledby="frequencia-boletim">
      <h3 id="frequencia-boletim">Frequência</h3>
      {frequencia.length === 0 ? <p>Nenhuma frequência registrada.</p> : (
        <div className="tabela-boletim">
          <table aria-labelledby="frequencia-boletim">
            <thead><tr>
              <th scope="col">Turma</th><th scope="col">Disciplina</th>
              <th scope="col">Data</th><th scope="col">Situação</th>
            </tr></thead>
            <tbody>
              {frequencia.map(({ id, turma, disciplina, data, presente }) => (
                <tr key={id}>
                  <th scope="row">{turma}</th>
                  <td>{disciplina}</td>
                  <td><time dateTime={data}>{dataFormatada(data)}</time></td>
                  <td>{presente ? 'Presente' : 'Falta'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
