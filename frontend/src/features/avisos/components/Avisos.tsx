import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm, useWatch } from 'react-hook-form'
import { Link, useParams } from 'react-router'
import { z } from 'zod'

import { ErroHttp, mensagemDeErro } from '../../../lib/http'
import {
  consultaAviso, consultaAvisos, consultaTurmas, publicarAviso, type ResumoAviso, type Turma,
} from '../api/avisos'

import './avisos.css'

const schema = z.object({
  titulo: z.string().trim().min(1, 'Informe o título.').max(150),
  mensagem: z.string().trim().min(1, 'Informe a mensagem.').max(5000),
  data: z.iso.date('Informe a data do aviso.'),
  publico: z.enum(['geral', 'turmas']),
  turmas: z.array(z.string()),
}).refine(({ publico, turmas }) => publico === 'geral' || turmas.length > 0, {
  path: ['turmas'], message: 'Selecione ao menos uma turma.',
})

function InfoAviso({ aviso }: { aviso: ResumoAviso }) {
  return <p>
    <time dateTime={aviso.data}>{aviso.data.split('-').reverse().join('/')}</time>
    {' · '}{aviso.geral ? 'Toda a escola' : aviso.nomes_turmas.join(', ')}
  </p>
}

export default function Avisos({ usuario, gestao, inicio }: { usuario: number; gestao: boolean; inicio: string }) {
  const parametro = useParams().avisoId
  const id = parametro === undefined ? null : Number(parametro)
  return (
    <div className="area-avisos">
      <Link to={id === null ? inicio : '/avisos'}>{id === null ? 'Voltar ao início' : 'Voltar aos avisos'}</Link>
      <h1>Avisos escolares</h1>
      {id === null ? <Lista usuario={usuario} gestao={gestao} />
        : Number.isSafeInteger(id) && id > 0 ? <Detalhe usuario={usuario} id={id} />
          : <p role="alert">Aviso indisponível.</p>}
    </div>
  )
}

function Lista({ usuario, gestao }: { usuario: number; gestao: boolean }) {
  const opcoes = consultaAvisos(usuario)
  const avisos = useQuery(opcoes)
  const turmas = useQuery({ ...consultaTurmas(usuario), enabled: gestao })
  const cliente = useQueryClient()
  return (
    <>
      {gestao && <Publicacao
        turmas={turmas.data ?? []}
        erroTurmas={turmas.isError}
        recarregarTurmas={() => void turmas.refetch()}
        atualizar={() => cliente.invalidateQueries({ queryKey: opcoes.queryKey, exact: true })}
      />}
      {avisos.isPending && <p role="status">Carregando avisos…</p>}
      {avisos.isError && <>
        <p role="alert">Não foi possível carregar os avisos.</p>
        <button type="button" onClick={() => void avisos.refetch()}>Tentar novamente</button>
      </>}
      {!avisos.isError && avisos.data?.length === 0 && <p>Nenhum aviso disponível.</p>}
      {!avisos.isError && !!avisos.data?.length && <ul>
        {avisos.data.map((aviso) => <li key={aviso.id}>
          <h2><Link to={`/avisos/${aviso.id}`}>{aviso.titulo}</Link></h2>
          <InfoAviso aviso={aviso} />
        </li>)}
      </ul>}
    </>
  )
}

function Detalhe({ usuario, id }: { usuario: number; id: number }) {
  const consulta = useQuery(consultaAviso(usuario, id))
  if (consulta.isPending) return <p role="status">Carregando aviso…</p>
  if (consulta.isError) return <>
    <p role="alert">{consulta.error instanceof ErroHttp && consulta.error.status === 404
      ? 'Aviso indisponível.' : 'Não foi possível abrir o aviso.'}</p>
    <button type="button" onClick={() => void consulta.refetch()}>Tentar novamente</button>
  </>
  return <article>
    <h2>{consulta.data.titulo}</h2>
    <InfoAviso aviso={consulta.data} />
    <p className="mensagem-aviso">{consulta.data.mensagem}</p>
  </article>
}

function Publicacao({ turmas, erroTurmas, recarregarTurmas, atualizar }: {
  turmas: Turma[]; erroTurmas: boolean; recarregarTurmas: () => void; atualizar: () => Promise<void>
}) {
  const { control, register, handleSubmit, reset, formState: { errors, isSubmitting } } = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema), defaultValues: { publico: 'geral', turmas: [] },
  })
  const publico = useWatch({ control, name: 'publico' })
  const gravar = useMutation({ mutationFn: publicarAviso, onSuccess: atualizar, networkMode: 'always', gcTime: 0 })
  return (
    <section>
      <h2>Publicar aviso</h2>
      <form noValidate onSubmit={handleSubmit(async ({ titulo, mensagem, data, publico, turmas }) => {
        try {
          await gravar.mutateAsync({ titulo, mensagem, data, geral: publico === 'geral', turmas: publico === 'geral' ? [] : turmas })
          reset()
        } catch { return }
      })}>
        <label>Título <input {...register('titulo')} maxLength={150} disabled={isSubmitting} /></label>
        <label>Mensagem <textarea {...register('mensagem')} maxLength={5000} rows={5} disabled={isSubmitting} /></label>
        <label>Data <input type="date" {...register('data')} disabled={isSubmitting} /></label>
        <label>Público
          <select {...register('publico')} disabled={isSubmitting}>
            <option value="geral">Toda a escola</option>
            <option value="turmas">Turmas selecionadas</option>
          </select>
        </label>
        {publico === 'turmas' && <fieldset disabled={isSubmitting}>
          <legend>Turmas do aviso</legend>
          {erroTurmas ? <>
            <p role="alert">Não foi possível carregar as turmas.</p>
            <button type="button" onClick={recarregarTurmas}>Tentar novamente</button>
          </> : turmas.map((turma) => (
            <label key={turma.id}><input type="checkbox" value={turma.id} {...register('turmas')} /> {turma.nome} ({turma.ano})</label>
          ))}
        </fieldset>}
        {Object.values(errors).map((erro, indice) => erro.message && <p key={indice} role="alert">{erro.message}</p>)}
        {gravar.isError && <p role="alert">{mensagemDeErro(gravar.error)}</p>}
        {gravar.isSuccess && <p role="status">Aviso registrado.</p>}
        <button type="submit" disabled={isSubmitting}>Publicar aviso</button>
      </form>
    </section>
  )
}
