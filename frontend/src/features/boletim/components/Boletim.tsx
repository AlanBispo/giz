import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'

import { BoletimIndividual, TabelaBoletim } from '../../../components/BoletimIndividual'
import { consultaBoletim, consultaTurmas } from '../api/boletim'

import './boletim.css'

export function Boletim({ usuario, gestao, inicio }: {
  usuario: number
  gestao: boolean
  inicio: string
}) {
  return (
    <div className="area-boletim">
      <Link to={inicio}>Voltar ao início</Link>
      <h1>{gestao ? 'Boletim por turma' : 'Meu boletim'}</h1>
      {gestao ? <SeletorDeTurma usuario={usuario} /> : <ResultadoBoletim usuario={usuario} />}
    </div>
  )
}

function SeletorDeTurma({ usuario }: { usuario: number }) {
  const [turma, selecionarTurma] = useState('')
  const consulta = useQuery(consultaTurmas(usuario))
  if (consulta.isPending) return <p role="status">Carregando turmas…</p>
  if (consulta.isError) {
    return (
      <>
        <p role="alert">Não foi possível carregar as turmas.</p>
        <button type="button" onClick={() => void consulta.refetch()}>Tentar novamente</button>
      </>
    )
  }
  if (!consulta.data.length) return <p>Nenhuma turma cadastrada.</p>

  return (
    <>
      <label>
        Turma
        <select value={turma} onChange={(evento) => selecionarTurma(evento.target.value)}>
          <option value="">Selecione uma turma</option>
          {consulta.data.map(({ id, nome, ano }) => (
            <option key={id} value={id}>{nome} ({ano})</option>
          ))}
        </select>
      </label>
      {turma && <ResultadoBoletim usuario={usuario} turma={turma} />}
    </>
  )
}

function ResultadoBoletim({ usuario, turma }: { usuario: number; turma?: string }) {
  const consulta = useQuery(consultaBoletim(usuario, turma))
  if (consulta.isPending) return <p role="status">Carregando boletim…</p>
  if (consulta.isError) {
    return (
      <>
        <p role="alert">Não foi possível carregar o boletim.</p>
        <button type="button" onClick={() => void consulta.refetch()}>Tentar novamente</button>
      </>
    )
  }

  if (!turma) return <BoletimIndividual boletim={consulta.data} />
  return (
    <>
      <p>Média mínima da escola <strong>{consulta.data.media_minima.replace('.', ',')}</strong></p>
      <TabelaBoletim linhas={consulta.data.linhas} daTurma />
    </>
  )
}
