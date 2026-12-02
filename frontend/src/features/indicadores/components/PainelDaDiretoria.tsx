import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'

import { consultaBimestres, consultaIndicadores, consultaTurmas } from '../api/indicadores'
import type { Indicadores, Situacao } from '../types'

import './painel-diretoria.css'

const nomeSituacao: Record<Situacao, string> = {
  sem_dados: 'Sem dados para calcular',
  parcial: 'Resultado parcial',
  completo: 'Registros completos',
}
const decimal = (valor: string) => valor.replace('.', ',')
const percentual = (valor: string | null) => valor === null ? '—' : `${decimal(valor)}%`

export default function PainelDaDiretoria({ usuario, inicio }: { usuario: number; inicio: string }) {
  const [turma, selecionarTurma] = useState('')
  const [bimestre, selecionarBimestre] = useState('')
  const turmas = useQuery(consultaTurmas(usuario))
  const bimestres = useQuery(consultaBimestres(usuario))
  const ano = turmas.data?.find(({ id }) => String(id) === turma)?.ano
  return (
    <div className="area-painel-diretoria">
      <Link to={inicio}>Voltar ao início</Link>
      <h1>Painel da diretoria</h1>
      <p>
        Desempenho é o aproveitamento das notas lançadas (pontos obtidos ÷ pontos possíveis). Frequência é a taxa de
        presença nas marcações registradas em aulas previstas. A cobertura compara registros feitos e esperados.
      </p>
      {turmas.isPending && <p role="status">Carregando turmas…</p>}
      {(turmas.isError || bimestres.isError) && <>
        <p role="alert">Não foi possível carregar as turmas e os bimestres.</p>
        <button type="button" onClick={() => { void turmas.refetch(); void bimestres.refetch() }}>Tentar novamente</button>
      </>}
      {turmas.data && (
        <div className="filtros-painel-diretoria">
          <label>Turma
            <select value={turma} onChange={(evento) => { selecionarTurma(evento.target.value); selecionarBimestre('') }}>
              <option value="">Selecione</option>
              {turmas.data.map(({ id, nome, ano }) => <option key={id} value={id}>{nome} ({ano})</option>)}
            </select>
          </label>
          <label>Período
            <select value={bimestre} disabled={!turma} onChange={(evento) => selecionarBimestre(evento.target.value)}>
              <option value="">Ano letivo inteiro</option>
              {bimestres.data?.filter((item) => item.ano === ano).map(({ id, numero }) => (
                <option key={id} value={id}>{numero}º bimestre</option>
              ))}
            </select>
          </label>
        </div>
      )}
      {turma && <Resultado key={`${turma}:${bimestre}`} usuario={usuario} turma={turma} bimestre={bimestre} />}
    </div>
  )
}

function Resultado({ usuario, turma, bimestre }: { usuario: number; turma: string; bimestre: string }) {
  const consulta = useQuery(consultaIndicadores(usuario, turma, bimestre))
  if (consulta.isPending) return <p role="status">Carregando indicadores…</p>
  if (consulta.isError) return <>
    <p role="alert">Não foi possível carregar os indicadores.</p>
    <button type="button" onClick={() => void consulta.refetch()}>Tentar novamente</button>
  </>
  const dados = consulta.data
  return (
    <>
      <p>
        {dados.turma} · {dados.bimestre ? `${dados.bimestre}º bimestre` : `ano letivo ${dados.ano}`} · registros até
        o dia anterior a {dados.hoje.split('-').reverse().join('/')}.
      </p>
      <div className="tabela-painel-diretoria">
        <table aria-label="Indicadores da turma">
          <thead>
            <tr>
              <th scope="col">Disciplina</th>
              <th scope="col">Desempenho</th>
              <th scope="col">Cobertura de notas</th>
              <th scope="col">Frequência</th>
              <th scope="col">Cobertura de frequência</th>
            </tr>
          </thead>
          <tbody>
            {dados.disciplinas.map((item) => (
              <Linha key={item.disciplina_id} rotulo={item.disciplina} indicadores={item} />
            ))}
          </tbody>
          <tfoot>
            <Linha rotulo="Turma toda" indicadores={dados.turma_toda} />
          </tfoot>
        </table>
      </div>
    </>
  )
}

function Linha({ rotulo, indicadores: { desempenho, frequencia } }: { rotulo: string; indicadores: Indicadores }) {
  return (
    <tr>
      <th scope="row">{rotulo}</th>
      <td>
        {percentual(desempenho.aproveitamento)}
        <small>{decimal(desempenho.pontos_obtidos)} de {decimal(desempenho.pontos_possiveis)} pontos</small>
      </td>
      <td>
        {percentual(desempenho.cobertura)}
        <small>{desempenho.notas_lancadas} de {desempenho.notas_esperadas} notas lançadas</small>
        <small>{nomeSituacao[desempenho.situacao]}</small>
      </td>
      <td>
        {percentual(frequencia.taxa_presenca)}
        <small>{frequencia.presencas} presenças e {frequencia.faltas} faltas em {frequencia.aulas} aulas previstas</small>
      </td>
      <td>
        {percentual(frequencia.cobertura)}
        <small>{frequencia.marcacoes_registradas} de {frequencia.marcacoes_esperadas} marcações</small>
        <small>{nomeSituacao[frequencia.situacao]}</small>
      </td>
    </tr>
  )
}
