import { zodResolver } from '@hookform/resolvers/zod'
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link } from 'react-router'
import { z } from 'zod'

import { consultaDisciplinas, consultaPainel, consultaTurmas, consultaVinculos } from '../api/painel'
import type { Filtros, Painel } from '../types'

import './painel.css'

const data = (valor: string) => valor.split('-').reverse().join('/')
const vazio: Filtros = { turma: '', disciplina: '', professor: '', de: '', ate: '' }
const dataOpcional = z.string().regex(/^(\d{4}-\d{2}-\d{2})?$/, 'Informe uma data válida.')
const filtrosSchema = z.object({
  turma: z.string(), disciplina: z.string(), professor: z.string(), de: dataOpcional, ate: dataOpcional,
}).refine(({ de, ate }) => !de || !ate || de <= ate, {
  message: 'A data final deve ser igual ou posterior à inicial.', path: ['ate'],
})

export default function PainelDaCoordenacao({ usuario, inicio }: { usuario: number; inicio: string }) {
  const [filtros, aplicar] = useState<Filtros>(vazio)
  return (
    <div className="area-painel">
      <Link to={inicio}>Voltar ao início</Link>
      <h1>Painel da coordenação</h1>
      <p>Chamadas de aulas previstas já passadas e notas com o prazo de lançamento vencido.</p>
      <FormularioDeFiltros usuario={usuario} aplicar={aplicar} />
      <Pendencias usuario={usuario} filtros={filtros} />
    </div>
  )
}

function FormularioDeFiltros({ usuario, aplicar }: { usuario: number; aplicar: (filtros: Filtros) => void }) {
  const turmas = useQuery(consultaTurmas(usuario))
  const disciplinas = useQuery(consultaDisciplinas(usuario))
  const vinculos = useQuery(consultaVinculos(usuario))
  const { register, handleSubmit, formState: { errors } } = useForm<Filtros>({
    resolver: zodResolver(filtrosSchema), defaultValues: vazio,
  })
  const professores = [...new Map(vinculos.data?.map((v) => [v.professor, v.nome_professor]))]
    .sort(([, a], [, b]) => a.localeCompare(b, 'pt-BR'))
  const falhou = turmas.isError || disciplinas.isError || vinculos.isError
  return (
    <form className="filtros-painel" noValidate onSubmit={handleSubmit(aplicar)}>
      <label>Turma
        <select {...register('turma')}>
          <option value="">Todas</option>
          {turmas.data?.map(({ id, nome, ano }) => <option key={id} value={id}>{nome} ({ano})</option>)}
        </select>
      </label>
      <label>Disciplina
        <select {...register('disciplina')}>
          <option value="">Todas</option>
          {disciplinas.data?.map(({ id, nome }) => <option key={id} value={id}>{nome}</option>)}
        </select>
      </label>
      <label>Professor
        <select {...register('professor')}>
          <option value="">Todos</option>
          {professores.map(([id, nome]) => <option key={id} value={id}>{nome}</option>)}
        </select>
      </label>
      <label>De
        <input type="date" {...register('de')} aria-invalid={errors.de ? true : undefined} />
      </label>
      <label>Até
        <input type="date" {...register('ate')} aria-invalid={errors.ate ? true : undefined} />
      </label>
      <button type="submit">Filtrar</button>
      {(errors.de ?? errors.ate) && <p role="alert">{(errors.de ?? errors.ate)?.message}</p>}
      {falhou && <p role="alert">Não foi possível carregar todas as opções de filtro.</p>}
    </form>
  )
}

function Pendencias({ usuario, filtros }: { usuario: number; filtros: Filtros }) {
  const consulta = useQuery(consultaPainel(usuario, filtros))
  if (consulta.isPending) return <p role="status">Carregando pendências…</p>
  if (consulta.isError) return <>
    <p role="alert">Não foi possível carregar as pendências.</p>
    <button type="button" onClick={() => void consulta.refetch()}>Tentar novamente</button>
  </>
  const painel: Painel = consulta.data
  return (
    <>
      <p>
        Situação em {data(painel.hoje)}{painel.de && `, a partir de ${data(painel.de)}`}. Prazo de lançamento: {painel.dias_lancamento_notas} dias após a data da
        atividade ou prova, ou da publicação, se posterior.{' '}
        <button type="button" disabled={consulta.isFetching} onClick={() => void consulta.refetch()}>
          {consulta.isFetching ? 'Atualizando…' : 'Atualizar painel'}
        </button>
      </p>
      <section aria-labelledby="chamadas-pendentes">
        <h2 id="chamadas-pendentes">Chamadas pendentes ({painel.chamadas.length})</h2>
        {painel.chamadas.length === 0 ? <p>Nenhuma chamada pendente.</p> : (
          <div className="tabela-painel">
            <table aria-labelledby="chamadas-pendentes">
              <thead><tr>
                <th scope="col">Aula</th><th scope="col">Turma e disciplina</th><th scope="col">Professor</th>
                <th scope="col">Situação</th><th scope="col">Consulta</th>
              </tr></thead>
              <tbody>
                {painel.chamadas.map((item) => (
                  <tr key={item.aula_id}>
                    <th scope="row">
                      <time dateTime={item.data}>{data(item.data)}</time>
                      {item.reposicao_de && <small>Reposição da aula de {data(item.reposicao_de)}</small>}
                    </th>
                    <td>{item.turma} · {item.disciplina}</td>
                    <td>{item.professores.join(', ') || 'Sem professor vinculado'}</td>
                    <td>
                      {item.situacao === 'ausente' ? 'Chamada ausente' : 'Chamada incompleta'}
                      <small>{item.registradas} de {item.esperadas} alunos marcados</small>
                    </td>
                    <td><Link to={`/diario?turma=${item.turma_id}&disciplina=${item.disciplina_id}&de=${item.data}&ate=${item.data}`}>
                      Abrir a aula no diário
                    </Link></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <section aria-labelledby="notas-atrasadas">
        <h2 id="notas-atrasadas">Notas atrasadas ({painel.notas.length})</h2>
        {painel.notas.length === 0 ? <p>Nenhuma nota atrasada.</p> : (
          <div className="tabela-painel">
            <table aria-labelledby="notas-atrasadas">
              <thead><tr>
                <th scope="col">Avaliação</th><th scope="col">Turma e disciplina</th><th scope="col">Professor</th>
                <th scope="col">Lançamento</th><th scope="col">Consulta</th>
              </tr></thead>
              <tbody>
                {painel.notas.map((item) => (
                  <tr key={item.publicacao_id}>
                    <th scope="row">
                      {item.titulo}
                      <small>
                        {item.tipo === 'prova' ? 'Prova' : 'Atividade'} · {item.bimestre}º bimestre ·{' '}
                        <time dateTime={item.data}>{data(item.data)}</time>
                      </small>
                    </th>
                    <td>{item.turma} · {item.disciplina}</td>
                    <td>{item.professores.join(', ') || 'Sem professor vinculado'}</td>
                    <td>
                      Prazo vencido em {data(item.prazo_lancamento)}
                      <small>{item.lancadas} de {item.esperadas} notas lançadas</small>
                    </td>
                    <td><Link to={`/notas?publicacao=${item.publicacao_id}`}>Abrir notas da avaliação</Link></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  )
}
