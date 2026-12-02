import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'

import { consultaFaltas, consultaFrequencia, consultaTurmas } from '../api/frequencia'
import { LancarChamada } from './Chamada'

import './frequencia.css'

const titulos = {
  chamada: 'Chamada',
  faltas: 'Minhas faltas',
  turma: 'Frequência por turma',
}

export function Frequencia({ usuario, modo, inicio }: {
  usuario: number
  modo: keyof typeof titulos
  inicio: string
}) {
  return (
    <div className="area-frequencia">
      <Link to={inicio}>Voltar ao início</Link>
      <h1>{titulos[modo]}</h1>
      {modo === 'chamada' && <LancarChamada usuario={usuario} />}
      {modo === 'faltas' && <MinhasFaltas usuario={usuario} />}
      {modo === 'turma' && <SelecaoDeTurma usuario={usuario} />}
    </div>
  )
}

function ErroDeConsulta({ mensagem, tentarNovamente }: {
  mensagem: string
  tentarNovamente: () => void
}) {
  return (
    <>
      <p role="alert">{mensagem}</p>
      <button type="button" onClick={tentarNovamente}>Tentar novamente</button>
    </>
  )
}

function Data({ valor }: { valor: string }) {
  return <time dateTime={valor}>{valor.split('-').reverse().join('/')}</time>
}

function MinhasFaltas({ usuario }: { usuario: number }) {
  const faltas = useQuery(consultaFaltas(usuario))
  if (faltas.isPending) return <p role="status">Carregando faltas…</p>
  if (faltas.isError) return (
    <ErroDeConsulta mensagem="Não foi possível carregar as faltas." tentarNovamente={() => void faltas.refetch()} />
  )
  if (!faltas.data.length) return <p>Nenhuma falta registrada.</p>

  return (
    <div className="tabela-frequencia">
      <table aria-label="Minhas faltas">
        <thead><tr><th scope="col">Data</th><th scope="col">Turma</th><th scope="col">Disciplina</th></tr></thead>
        <tbody>
          {faltas.data.map(({ id, data, turma, disciplina }) => (
            <tr key={id}>
              <td><Data valor={data} /></td><td>{turma}</td><td>{disciplina}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function SelecaoDeTurma({ usuario }: { usuario: number }) {
  const [parametros] = useSearchParams()
  const [turma, selecionar] = useState(() => parametros.get('turma') ?? '')
  const turmas = useQuery(consultaTurmas(usuario))
  if (turmas.isPending) return <p role="status">Carregando turmas…</p>
  if (turmas.isError) return (
    <ErroDeConsulta mensagem="Não foi possível carregar as turmas." tentarNovamente={() => void turmas.refetch()} />
  )
  if (!turmas.data.length) return <p>Nenhuma turma cadastrada.</p>

  return (
    <>
      <label>
        Turma
        <select value={turma} onChange={(evento) => selecionar(evento.target.value)}>
          <option value="">Selecione uma turma</option>
          {turmas.data.map(({ id, nome, ano }) => <option key={id} value={id}>{nome} ({ano})</option>)}
        </select>
      </label>
      {turma && turmas.data.some(({ id }) => String(id) === turma) && <ConsultaDaTurma usuario={usuario} turma={turma} />}
    </>
  )
}

function ConsultaDaTurma({ usuario, turma }: { usuario: number; turma: string }) {
  const consulta = useQuery(consultaFrequencia(usuario, turma))
  if (consulta.isPending) return <p role="status">Carregando frequência…</p>
  if (consulta.isError) return (
    <ErroDeConsulta mensagem="Não foi possível carregar a frequência." tentarNovamente={() => void consulta.refetch()} />
  )
  if (!consulta.data.length) return <p>Nenhuma presença ou falta registrada nesta turma.</p>

  return (
    <div className="tabela-frequencia">
      <table aria-label="Frequência da turma selecionada">
        <thead>
          <tr>
            <th scope="col">Data</th>
            <th scope="col">Disciplina</th>
            <th scope="col">Aluno</th>
            <th scope="col">Situação</th>
          </tr>
        </thead>
        <tbody>
          {consulta.data.map(({ id, data, disciplina, aluno, matricula, presente }) => (
            <tr key={id}>
              <td><Data valor={data} /></td>
              <td>{disciplina}</td>
              <th scope="row">{aluno}<small>Matrícula {matricula}</small></th>
              <td>{presente ? 'Presente' : 'Falta'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
