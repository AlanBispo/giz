import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'

import { BoletimIndividual } from '../../../components/BoletimIndividual'
import { TabelaResultadoAnual } from '../../../components/TabelaResultadoAnual'

import { consultaAcompanhamento, consultaAlunos } from '../api/responsaveis'

const data = (valor: string) => valor.split('-').reverse().join('/')
const dataHora = new Intl.DateTimeFormat('pt-BR', {
  dateStyle: 'short', timeStyle: 'short', timeZone: 'America/Sao_Paulo',
})

export default function Acompanhamento({ usuario, inicio }: { usuario: number; inicio: string }) {
  const alunos = useQuery(consultaAlunos(usuario))
  const [selecao, selecionar] = useState('')
  const selecionado = alunos.isError ? undefined : alunos.data?.find(({ id }) => String(id) === selecao)
  const consulta = useQuery(consultaAcompanhamento(usuario, selecionado ? selecao : '', selecionado?.areas ?? []))
  const dados = consulta.isError ? undefined : consulta.data

  return (
    <>
      <Link to={inicio}>Voltar ao início</Link>
      <h1>Acompanhamento escolar</h1>
      {alunos.isPending && <p role="status">Carregando alunos…</p>}
      {alunos.isError && <>
        <p role="alert">Não foi possível carregar os alunos acompanhados.</p>
        <button type="button" onClick={() => void alunos.refetch()}>Tentar novamente</button>
      </> }
      {alunos.data?.length === 0 && <p>Nenhum vínculo vigente.</p>}
      {!alunos.isError && !!alunos.data?.length && (
        <label>Aluno
          <select value={selecionado ? selecao : ''} onChange={(evento) => selecionar(evento.target.value)}>
            <option value="">Selecione</option>
            {alunos.data.map(({ id, nome }) => <option key={id} value={id}>{nome}</option>)}
          </select>
        </label>
      )}
      {selecionado && consulta.isPending && <p role="status">Carregando acompanhamento…</p>}
      {consulta.isError && (
        <>
          <p role="alert">O acompanhamento está indisponível.</p>
          <button type="button" onClick={async () => {
            const atual = await alunos.refetch()
            if (atual.data?.some(({ id }) => String(id) === selecao)) await consulta.refetch()
          }}>Atualizar vínculos</button>
        </>
      )}
      {selecionado && dados && (
        <>
          <h2>{dados.aluno.nome}</h2>
          {dados.boletim === null && <p>Boletim indisponível.</p>}
          {dados.boletim && <BoletimIndividual
            key={dados.aluno.id}
            boletim={dados.boletim}
            confirmarAcesso={async () => {
              const atual = await consulta.refetch()
              return atual.isSuccess && atual.data.boletim === dados.boletim
            }}
          />}
          {dados.resultado_anual && <section>
            <h3>Resultado anual</h3>
            <TabelaResultadoAnual itens={dados.resultado_anual} />
          </section>}
          {dados.notas && <section>
            <h3>Notas de atividades e provas</h3>
            {dados.notas.length ? <ul>
              {dados.notas.map(({ id, publicacao, valor }) => <li key={id}>
                {publicacao.titulo} · {publicacao.tipo === 'prova' ? 'Prova' : 'Atividade'} · {publicacao.nome_turma}
                {' · '}{publicacao.nome_disciplina} · {data(publicacao.data)} · {valor.replace('.', ',')}
              </li>)}
            </ul> : <p>Nenhuma nota lançada.</p>}
          </section>}
          {dados.frequencia && <section>
            <h3>Frequência</h3>
            {dados.frequencia.length ? <ul>
              {dados.frequencia.map((item) => <li key={item.id}>
                {data(item.data)} · {item.turma} · {item.disciplina} · {item.presente ? 'Presente' : 'Falta'}
              </li>)}
            </ul> : <p>Nenhuma frequência registrada.</p>}
          </section>}
          {dados.atividades && <section>
            <h3>Atividades e entregas</h3>
            {dados.atividades.length ? <ul>
              {dados.atividades.map((item) => <li key={item.id}>
                <strong>{item.titulo}</strong> · {item.nome_turma} · {item.nome_disciplina} · {data(item.data)}
                {item.descricao && <p>{item.descricao}</p>}
                {item.prazo_entrega && <p>
                  Prazo {data(item.prazo_entrega)} · {item.corrigida ? 'Corrigida' :
                    item.enviada_em ? 'Entregue, aguardando correção' : 'Pendente'}
                  {item.enviada_em && ` · Enviada em ${dataHora.format(new Date(item.enviada_em))}`}
                </p>}
              </li>)}
            </ul> : <p>Nenhuma atividade encontrada.</p>}
          </section>}
        </>
      )}
    </>
  )
}
