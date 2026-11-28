import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'

import { BoletimIndividual, TabelaBoletim } from '../../../components/BoletimIndividual'
import {
  consultaAlunosDaTurma, consultaBoletimDaTurma, consultaBoletimIndividual, consultaTurmas,
} from '../api/boletim'

import './boletim.css'

export default function Boletim({ usuario, gestao, inicio }: {
  usuario: number
  gestao: boolean
  inicio: string
}) {
  return (
    <div className="area-boletim">
      <Link to={inicio}>Voltar ao início</Link>
      <h1>{gestao ? 'Boletim por turma' : 'Meu boletim'}</h1>
      {gestao ? <SeletorDeTurma usuario={usuario} /> : <ResultadoIndividual usuario={usuario} />}
    </div>
  )
}

function FalhaDeConsulta({ mensagem, tentar }: { mensagem: string; tentar: () => void }) {
  return <>
    <p role="alert">{mensagem}</p>
    <button type="button" onClick={tentar}>Tentar novamente</button>
  </>
}

function SeletorDeTurma({ usuario }: { usuario: number }) {
  const [turma, selecionarTurma] = useState('')
  const consulta = useQuery(consultaTurmas(usuario))
  if (consulta.isPending) return <p role="status">Carregando turmas…</p>
  if (consulta.isError) return <FalhaDeConsulta mensagem="Não foi possível carregar as turmas." tentar={() => void consulta.refetch()} />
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
      {turma && <SeletorDeAluno key={turma} usuario={usuario} turma={turma} />}
    </>
  )
}

function SeletorDeAluno({ usuario, turma }: { usuario: number; turma: string }) {
  const [aluno, selecionarAluno] = useState('')
  const consulta = useQuery(consultaAlunosDaTurma(usuario, turma))
  return (
    <>
      {consulta.isPending && <p role="status">Carregando alunos…</p>}
      {consulta.isError && <FalhaDeConsulta mensagem="Não foi possível carregar os alunos." tentar={() => void consulta.refetch()} />}
      {consulta.data && !consulta.isError && (
        <label>Aluno
          <select value={aluno} onChange={(evento) => selecionarAluno(evento.target.value)}>
            <option value="">Todos os alunos</option>
            {consulta.data.map(({ id, nome, email }) => (
              <option key={id} value={id}>{nome} ({email || `aluno ${id}`})</option>
            ))}
          </select>
        </label>
      )}
      {aluno && !consulta.isError
        ? <ResultadoIndividual key={aluno} usuario={usuario} selecao={{ turma, aluno }} />
        : <ResultadoDaTurma usuario={usuario} turma={turma} />}
    </>
  )
}

function ResultadoDaTurma({ usuario, turma }: { usuario: number; turma: string }) {
  const consulta = useQuery(consultaBoletimDaTurma(usuario, turma))
  if (consulta.isPending) return <p role="status">Carregando boletim…</p>
  if (consulta.isError) return <FalhaDeConsulta mensagem="Não foi possível carregar o boletim." tentar={() => void consulta.refetch()} />
  return (
    <>
      <p>Média mínima da escola <strong>{consulta.data.media_minima.replace('.', ',')}</strong></p>
      <TabelaBoletim linhas={consulta.data.linhas} daTurma />
    </>
  )
}

function ResultadoIndividual({ usuario, selecao }: { usuario: number; selecao?: { turma: string; aluno: string } }) {
  const consulta = useQuery(consultaBoletimIndividual(usuario, selecao))
  if (consulta.isPending) return <p role="status">Carregando boletim…</p>
  if (consulta.isError) return <FalhaDeConsulta mensagem="Não foi possível carregar o boletim." tentar={() => void consulta.refetch()} />
  return <BoletimIndividual boletim={consulta.data} />
}
