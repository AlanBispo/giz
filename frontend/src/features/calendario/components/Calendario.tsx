import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'

import { consultaCalendario, consultaOpcoesCalendario } from '../api/calendario'
import { nomeTipo, type Item } from '../types'
import { CancelarAula, RegistrarItem } from './FormulariosCalendario'

import './calendario.css'

function Data({ dia }: { dia: string }) {
  return <time dateTime={dia}>{dia.split('-').reverse().join('/')}</time>
}

export default function Calendario({ usuario, gestao, inicio }: { usuario: number; gestao: boolean; inicio: string }) {
  const [ano, selecionarAno] = useState('')
  const [aula, selecionarAula] = useState<Item | null>(null)
  const opcoesCalendario = consultaCalendario(usuario)
  const calendario = useQuery(opcoesCalendario)
  const opcoesGestao = useQuery({ ...consultaOpcoesCalendario(usuario), enabled: gestao })
  const cliente = useQueryClient()
  const anos = [...new Set((calendario.data ?? []).map((item) => item.ano))].sort((a, b) => b - a)
  const itens = (calendario.data ?? []).filter((item) => !ano || String(item.ano) === ano)
  const atualizar = () => cliente.invalidateQueries({ queryKey: opcoesCalendario.queryKey })

  return (
    <div className="area-calendario">
      <Link to={inicio}>Voltar ao início</Link>
      <h1>Calendário escolar</h1>
      {calendario.isPending && <p role="status">Carregando datas…</p>}
      {calendario.isError && (
        <>
          <p role="alert">Não foi possível carregar o calendário.</p>
          <button type="button" onClick={() => void calendario.refetch()}>Tentar novamente</button>
        </>
      )}
      {calendario.data && (
        <>
          {anos.length > 1 && (
            <label>
              Ano letivo
              <select value={ano} onChange={(evento) => selecionarAno(evento.target.value)}>
                <option value="">Todos</option>
                {anos.map((valor) => <option key={valor} value={valor}>{valor}</option>)}
              </select>
            </label>
          )}
          {itens.length === 0 ? <p>Nenhuma data cadastrada.</p> : (
            <div className="tabela-calendario">
              <table aria-label="Datas do calendário escolar">
                <thead>
                  <tr>
                    <th scope="col">Data</th>
                    <th scope="col">Atividade</th>
                    <th scope="col">Turma</th>
                    <th scope="col">Chamada</th>
                    {gestao && <th scope="col">Ações</th>}
                  </tr>
                </thead>
                <tbody>
                  {itens.map((item) => (
                    <tr key={item.id}>
                      <th scope="row"><Data dia={item.data} /><small>{item.numero_bimestre}º bimestre</small></th>
                      <td>
                        {item.titulo || item.nome_disciplina || nomeTipo[item.tipo]}
                        {item.cancelada && <small>Aula cancelada</small>}
                        {item.eh_reposicao && (
                          <small>Reposição{item.data_original && <> de <Data dia={item.data_original} /></>}</small>
                        )}
                        {item.reposicao_em && (
                          <small>Reposição em <Data dia={item.reposicao_em} />
                            {item.reposicao_cancelada && ' (cancelada)'}
                          </small>
                        )}
                      </td>
                      <td>{item.nome_turma ?? 'Toda a escola'}</td>
                      <td>{item.tipo === 'aula'
                        ? item.cancelada ? 'Dispensada' : item.chamada_registrada ? 'Registrada' : 'Prevista'
                        : '—'}</td>
                      {gestao && (
                        <td>
                          {item.tipo === 'aula' && !item.reposicao_em && (
                            <button type="button" onClick={() => selecionarAula(item)}
                              aria-label={`${item.cancelada ? 'Agendar reposição' : 'Cancelar ou remarcar aula'} de ${item.nome_disciplina}, ${item.nome_turma}, ${item.data}`}>
                              {item.cancelada ? 'Agendar reposição' : 'Cancelar ou remarcar'}
                            </button>
                          )}
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
      {gestao && (
        <>
          {opcoesGestao.isPending && <p role="status">Carregando opções de cadastro…</p>}
          {opcoesGestao.isError && (
            <>
              <p role="alert">Não foi possível carregar as opções de cadastro.</p>
              <button type="button" onClick={() => void opcoesGestao.refetch()}>Recarregar opções</button>
            </>
          )}
          {opcoesGestao.data && (
            <>
              {aula && <CancelarAula key={aula.id} aula={aula} opcoes={opcoesGestao.data}
                atualizar={atualizar} fechar={() => selecionarAula((atual) => atual?.id === aula.id ? null : atual)} />}
              <RegistrarItem opcoes={opcoesGestao.data} atualizar={atualizar} />
            </>
          )}
        </>
      )}
    </div>
  )
}
