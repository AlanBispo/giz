import { zodResolver } from '@hookform/resolvers/zod'
import { useIsMutating, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { useSearchParams } from 'react-router'
import { z } from 'zod'

import { ErroHttp, mensagemDeErro } from '../../../lib/http'
import { consultaChamada, consultaVinculos, salvarChamada } from '../api/frequencia'
import type { Chamada, Marcacao } from '../types'

const filtroSchema = z.object({
  vinculo: z.string().regex(/^[1-9]\d*$/, 'Selecione uma turma e disciplina.'),
  data: z.iso.date({ error: 'Informe a data da chamada.' }),
})
type Filtro = z.infer<typeof filtroSchema>
const chaveSalvarChamada = (usuario: number) => ['frequencia', usuario, 'salvar-chamada'] as const

export function LancarChamada({ usuario }: { usuario: number }) {
  const vinculos = useQuery(consultaVinculos(usuario))
  const salvando = useIsMutating({ mutationKey: chaveSalvarChamada(usuario) }) > 0
  const [parametros] = useSearchParams()
  const [inicial] = useState(() => filtroSchema.safeParse({
    vinculo: parametros.get('vinculo'), data: parametros.get('data'),
  }).data)
  const [abertura, selecionar] = useState<{ filtro: Filtro; numero: number } | undefined>(
    inicial ? { filtro: inicial, numero: 0 } : undefined,
  )
  const { register, handleSubmit, formState: { errors } } = useForm<Filtro>({
    resolver: zodResolver(filtroSchema),
    defaultValues: inicial ?? { vinculo: '', data: '' },
  })

  if (vinculos.isPending) return <p role="status">Carregando turmas e disciplinas…</p>
  if (!vinculos.data) return (
    <>
      <p role="alert">Não foi possível carregar as turmas e disciplinas.</p>
      <button type="button" onClick={() => void vinculos.refetch()}>Tentar novamente</button>
    </>
  )
  if (!vinculos.data.length) return <p>Nenhuma turma e disciplina atribuída a você.</p>
  const vinculoSelecionado = vinculos.data.find(({ id }) => String(id) === abertura?.filtro.vinculo)

  return (
    <>
      <form noValidate onSubmit={handleSubmit((valores) => {
        if (!salvando) {
          selecionar((anterior) => ({ filtro: valores, numero: (anterior?.numero ?? 0) + 1 }))
        }
      })}>
        <label>
          Turma e disciplina
          <select {...register('vinculo')} aria-invalid={Boolean(errors.vinculo)} disabled={salvando}>
            <option value="">Selecione</option>
            {vinculos.data.map(({ id, nome_turma, nome_disciplina }) => (
              <option key={id} value={id}>{nome_turma} · {nome_disciplina}</option>
            ))}
          </select>
          {errors.vinculo && <span role="alert">{errors.vinculo.message}</span>}
        </label>
        <label>
          Data da chamada
          <input type="date" {...register('data')} aria-invalid={Boolean(errors.data)} disabled={salvando} />
          {errors.data && <span role="alert">{errors.data.message}</span>}
        </label>
        <button type="submit" disabled={salvando}>Abrir chamada</button>
      </form>
      {abertura && vinculoSelecionado && (
        <Folha
          key={abertura.numero}
          usuario={usuario}
          filtro={abertura.filtro}
          titulo={`${vinculoSelecionado.nome_turma} · ${vinculoSelecionado.nome_disciplina}`}
        />
      )}
    </>
  )
}

function Folha({ usuario, titulo, filtro: { vinculo, data } }: {
  usuario: number
  titulo: string
  filtro: Filtro
}) {
  const opcoes = consultaChamada(usuario, vinculo, data)
  const consulta = useQuery(opcoes)
  const cliente = useQueryClient()
  const gravar = useMutation({
    mutationKey: chaveSalvarChamada(usuario),
    mutationFn: ({ versao, marcacoes }: { versao: number; marcacoes: Marcacao[] }) =>
      salvarChamada(vinculo, data, versao, marcacoes),
    onSuccess: async (chamada) => {
      await cliente.cancelQueries({ queryKey: opcoes.queryKey, exact: true })
      cliente.setQueryData(opcoes.queryKey, chamada)
    },
    networkMode: 'always',
    gcTime: 0,
  })

  if (consulta.isPending) return <p role="status">Carregando chamada…</p>
  if (consulta.isError) return (
    <>
      <p role="alert">{consulta.error instanceof ErroHttp && consulta.error.status === 400
        ? mensagemDeErro(consulta.error) : 'Não foi possível carregar a chamada.'}</p>
      <button type="button" onClick={() => void consulta.refetch()}>Tentar novamente</button>
    </>
  )
  const chamada = consulta.data
  const conflito = gravar.error instanceof ErroHttp && gravar.error.status === 409
  const matriculas = chamada.alunos.map(({ matricula }) => matricula).join(',')
  return (
    <section className="folha-chamada">
      <h2>Chamada de <time dateTime={data}>{data.split('-').reverse().join('/')}</time></h2>
      <p>{titulo}</p>
      {chamada.aula_cancelada && <p role="status">Aula cancelada. As marcações anteriores ficam disponíveis para consulta.</p>}
      {gravar.isError && <p role="alert">
        {mensagemDeErro(gravar.error, { marcacoes: 'Marcações' })}
      </p>}
      {conflito && (
        <button type="button" disabled={consulta.isFetching} onClick={async () => {
          if ((await consulta.refetch()).isSuccess) gravar.reset()
        }}>Descartar alterações e recarregar chamada</button>
      )}
      {gravar.isSuccess && <p role="status">Chamada salva.</p>}
      <FormularioChamada
        key={`${chamada.versao}:${matriculas}`}
        chamada={chamada}
        salvando={gravar.isPending}
        bloqueado={chamada.aula_cancelada || conflito || consulta.isFetching}
        salvar={(marcacoes) => gravar.mutate({ versao: chamada.versao, marcacoes })}
      />
    </section>
  )
}

const marcacoesSchema = z.object({
  marcacoes: z.array(z.object({ situacao: z.enum(['', 'presente', 'falta']) })),
})
type CamposChamada = z.infer<typeof marcacoesSchema>

function FormularioChamada({ chamada, salvando, bloqueado, salvar }: {
  chamada: Chamada
  salvando: boolean
  bloqueado: boolean
  salvar: (marcacoes: Marcacao[]) => void
}) {
  const { register, handleSubmit, formState: { isDirty, dirtyFields } } = useForm<CamposChamada>({
    resolver: zodResolver(marcacoesSchema),
    defaultValues: { marcacoes: chamada.alunos.map(({ presente }) => ({
      situacao: presente === null ? '' : presente ? 'presente' : 'falta',
    })) },
  })

  if (!chamada.alunos.length) return <p>Nenhum aluno matriculado nesta turma.</p>

  return (
    <form onSubmit={handleSubmit(({ marcacoes }) => {
      const itens = marcacoes.flatMap(({ situacao }, indice) => (
        situacao && dirtyFields.marcacoes?.[indice]?.situacao
          ? [{ matricula: chamada.alunos[indice].matricula, presente: situacao === 'presente' }] : []
      ))
      if (itens.length) salvar(itens)
    })}>
      <div className="tabela-frequencia">
        <table aria-label="Chamada da turma">
          <thead><tr><th scope="col">Aluno</th><th scope="col">Situação</th></tr></thead>
          <tbody>
            {chamada.alunos.map(({ matricula, nome, presente }, indice) => (
              <tr key={matricula}>
                <th scope="row">{nome}<small>Matrícula {matricula}</small></th>
                <td>
                  <select
                    {...register(`marcacoes.${indice}.situacao`)}
                    aria-label={`Situação de ${nome}, matrícula ${matricula}`}
                    disabled={salvando || bloqueado}
                  >
                    {presente === null && <option value="">Sem registro</option>}
                    <option value="presente">Presente</option>
                    <option value="falta">Falta</option>
                  </select>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <button type="submit" disabled={!isDirty || salvando || bloqueado}>
        {salvando ? 'Salvando…' : 'Salvar chamada'}
      </button>
    </form>
  )
}
