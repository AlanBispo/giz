import type { ReactNode } from 'react'

import type { Apuracao } from '../lib/resultadoAnual'

import './tabela-resultado-anual.css'

const nomeResultado: Record<Apuracao['resultado'], string> = {
  aprovado: 'Aprovado',
  aprovado_recuperacao: 'Aprovado após recuperação',
  reprovado: 'Reprovado',
  reprovado_frequencia: 'Reprovado por frequência',
  pendente: 'Pendente',
}
const decimal = (valor: string | null) => valor?.replace('.', ',') ?? '—'
const dataHora = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short', timeZone: 'America/Sao_Paulo' })

export function TabelaResultadoAnual({ itens, mostrarAluno = false, acao }: {
  itens: Apuracao[]
  mostrarAluno?: boolean
  acao?: (item: Apuracao) => ReactNode
}) {
  if (!itens.length) return <p>Nenhum resultado para apurar.</p>
  const bimestres = [...new Set(itens.flatMap(({ notas }) => notas.map(({ bimestre }) => bimestre)))].sort((a, b) => a - b)
  return (
    <div className="tabela-resultado-anual">
      <table aria-label="Resultado anual">
        <thead>
          <tr>
            <th scope="col">{mostrarAluno ? 'Aluno' : 'Disciplina'}</th>
            {mostrarAluno && <th scope="col">Disciplina</th>}
            <th scope="col">Ano</th>
            {bimestres.map((numero) => <th key={numero} scope="col">{numero}º bim.</th>)}
            <th scope="col">Média anual</th>
            <th scope="col">Recuperação</th>
            <th scope="col">Nota final</th>
            <th scope="col">Frequência</th>
            <th scope="col">Resultado</th>
            {acao && <th scope="col">Recuperação do professor</th>}
          </tr>
        </thead>
        <tbody>
          {itens.map((item) => (
            <tr key={`${item.aluno_id}:${item.disciplina_id}:${item.ano}`}>
              <th scope="row">{mostrarAluno ? item.aluno : item.disciplina}</th>
              {mostrarAluno && <td>{item.disciplina}</td>}
              <td>{item.ano}</td>
              {bimestres.map((numero) => (
                <td key={numero}>{decimal(item.notas.find(({ bimestre }) => bimestre === numero)?.nota ?? null)}</td>
              ))}
              <td>{decimal(item.media_anual)}</td>
              <td>{decimal(item.recuperacao)}</td>
              <td>{decimal(item.nota_final)}</td>
              <td>{item.frequencia ? `${decimal(item.frequencia)}%` : 'Sem chamada'}</td>
              <td>
                {nomeResultado[item.resultado]}
                {item.pendencias.map((pendencia) => <small key={pendencia}>{pendencia}</small>)}
                {item.fechado_em
                  ? <small>Fechado em {dataHora.format(new Date(item.fechado_em))} por {item.fechado_por}</small>
                  : item.resultado !== 'pendente' && <small>Provisório</small>}
                {item.regra && <details>
                  <summary>Regra aplicada (média mínima {decimal(item.regra.media_minima)})</summary>
                  <p>{item.regra.descricao}</p>
                </details>}
              </td>
              {acao && <td>{acao(item)}</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
