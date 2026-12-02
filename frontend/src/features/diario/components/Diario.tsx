import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useSearchParams } from 'react-router'
import { z } from 'zod'

import { mensagemDeErro } from '../../../lib/http'
import { consultaDiario, salvarConteudo, type AulaDiario } from '../api/diario'

import './diario.css'

const dataOpcional = z.union([z.iso.date(), z.literal('')])
const filtrosSchema = z.object({ turma: z.string().regex(/^\d*$/), disciplina: z.string().regex(/^\d*$/), de: dataOpcional, ate: dataOpcional })
  .refine(({ de, ate }) => !de || !ate || de <= ate, { path: ['ate'], message: 'A data final deve ser igual ou posterior à inicial.' })
const semFiltros = { turma: '', disciplina: '', de: '', ate: '' }
const conteudoSchema = z.object({ conteudo: z.string().trim().min(1, 'Informe o conteúdo.').max(5000) })

export default function Diario({ usuario, professor, inicio }: { usuario: number; professor: boolean; inicio: string }) {
  const [parametros] = useSearchParams()
  const [iniciais] = useState(() => filtrosSchema.safeParse({
    turma: parametros.get('turma') ?? '', disciplina: parametros.get('disciplina') ?? '',
    de: parametros.get('de') ?? '', ate: parametros.get('ate') ?? '',
  }).data ?? semFiltros)
  const [filtros, filtrar] = useState(iniciais)
  const [pagina, irParaPagina] = useState(1)
  const consulta = useQuery(consultaDiario(usuario, filtros, pagina))
  const cliente = useQueryClient()
  const [edicao, editar] = useState<AulaDiario | null>(null)
  const { register, handleSubmit, reset, formState: { errors } } = useForm({
    resolver: zodResolver(filtrosSchema), defaultValues: iniciais,
  })
  const aulas = consulta.data?.results ?? []
  const opcoes = consulta.data?.opcoes ?? []
  const turmas = new Map(opcoes.map((item) => [item.turma_id, `${item.turma__nome} (${item.turma__ano_letivo__ano})`]))
  const disciplinas = new Map(opcoes.map((item) => [item.disciplina_id, item.disciplina__nome]))
  const atualizar = () => cliente.invalidateQueries({ queryKey: ['diario', usuario] })

  return (
    <div className="area-diario">
      <Link to={inicio}>Voltar ao início</Link>
      <h1>Diário de classe</h1>
      {professor && <p><Link to="/frequencia">Consultar outras chamadas</Link></p>}
      {consulta.isPending && <p role="status">Carregando aulas…</p>}
      {consulta.isError && <>
        <p role="alert">Não foi possível carregar o diário.</p>
        <button type="button" onClick={() => void consulta.refetch()}>Tentar novamente</button>
      </>}
      {opcoes.length > 0 && (
        <form className="filtros-diario" noValidate onSubmit={handleSubmit((dados) => { filtrar(dados); irParaPagina(1) })}>
          <label>Turma
            <select {...register('turma')}>
              <option value="">Todas</option>
              {[...turmas].map(([id, nome]) => <option key={id} value={id}>{nome}</option>)}
            </select>
          </label>
          <label>Disciplina
            <select {...register('disciplina')}>
              <option value="">Todas</option>
              {[...disciplinas].map(([id, nome]) => <option key={id} value={id}>{nome}</option>)}
            </select>
          </label>
          <label>De <input type="date" {...register('de')} /></label>
          <label>Até <input type="date" {...register('ate')} /></label>
          {(errors.de || errors.ate) && <p role="alert">{errors.de?.message ?? errors.ate?.message}</p>}
          <button type="submit">Filtrar</button>
          <button type="button" onClick={() => { reset(semFiltros); filtrar(semFiltros); irParaPagina(1) }}>Limpar filtros</button>
        </form>
      )}
      {edicao && <EditarConteudo key={`${edicao.id}:${edicao.versao}`} aula={edicao} atualizar={atualizar}
        fechar={() => editar((atual) => atual === edicao ? null : atual)} />}
      {consulta.data && (aulas.length === 0 ? <p>Nenhuma aula no período selecionado.</p> : (
        <ul className="aulas-diario">
          {aulas.map((aula) => (
            <li key={aula.id}>
              <h2>{aula.nome_disciplina} · {aula.nome_turma}</h2>
              <p><time dateTime={aula.data}>{aula.data.split('-').reverse().join('/')}</time>
                {aula.cancelada && ' · Aula cancelada'}
              </p>
              <p>{aula.tem_chamada
                ? aula.tem_faltas ? 'Chamada registrada com faltas' : 'Chamada registrada sem faltas lançadas'
                : aula.cancelada ? 'Chamada dispensada' : 'Chamada sem registro'}</p>
              {aula.conteudo ? <p className="conteudo-diario">{aula.conteudo}</p> : <p>Conteúdo sem registro.</p>}
              {aula.vinculo !== null && (
                <div className="acoes-diario">
                  <Link to={`/frequencia?vinculo=${aula.vinculo}&data=${aula.data}`}>Abrir chamada</Link>
                  {!aula.cancelada && <button type="button" onClick={() => editar(aula)}>
                    {aula.conteudo ? 'Corrigir conteúdo' : 'Registrar conteúdo'}
                  </button>}
                </div>
              )}
            </li>
          ))}
        </ul>
      ))}
      {(consulta.data?.previous || consulta.data?.next) && (
        <nav aria-label="Páginas do diário">
          <button type="button" disabled={!consulta.data.previous} onClick={() => irParaPagina(pagina - 1)}>
            Anterior
          </button>
          <span>Página {pagina}</span>
          <button type="button" disabled={!consulta.data.next} onClick={() => irParaPagina(pagina + 1)}>
            Próxima
          </button>
        </nav>
      )}
    </div>
  )
}

function EditarConteudo({ aula, atualizar, fechar }: {
  aula: AulaDiario; atualizar: () => Promise<void>; fechar: () => void
}) {
  const { register, handleSubmit, setError, setFocus, formState: { errors, isSubmitting } } = useForm({
    resolver: zodResolver(conteudoSchema), defaultValues: { conteudo: aula.conteudo },
  })
  const gravar = useMutation({
    mutationFn: (conteudo: string) => salvarConteudo(aula, conteudo),
    onSuccess: atualizar, networkMode: 'always', gcTime: 0,
  })
  useEffect(() => setFocus('conteudo'), [setFocus])
  return (
    <section>
      <h2>Conteúdo de {aula.nome_disciplina} · {aula.nome_turma}</h2>
      <p><time dateTime={aula.data}>{aula.data.split('-').reverse().join('/')}</time></p>
      <form onSubmit={handleSubmit(async ({ conteudo }) => {
        try {
          await gravar.mutateAsync(conteudo)
          fechar()
        } catch (erro) {
          setError('root', { message: mensagemDeErro(erro) })
          await atualizar()
        }
      })} noValidate>
        <label>Conteúdo ministrado
          <textarea {...register('conteudo')} rows={5} maxLength={5000} disabled={isSubmitting} />
        </label>
        {errors.conteudo && <p role="alert">{errors.conteudo.message}</p>}
        {errors.root && <p role="alert">{errors.root.message}</p>}
        <button type="submit" disabled={isSubmitting}>Salvar conteúdo</button>
        <button type="button" disabled={isSubmitting} onClick={fechar}>Fechar</button>
      </form>
    </section>
  )
}
