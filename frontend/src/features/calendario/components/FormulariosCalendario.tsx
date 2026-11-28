import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation } from '@tanstack/react-query'
import { useEffect } from 'react'
import { useForm, useWatch } from 'react-hook-form'
import { z } from 'zod'

import { mensagemDeErro } from '../../../lib/http'
import { cancelarAula, registrarItem } from '../api/calendario'
import { nomeTipo, tipoItem, type Item, type Opcoes } from '../types'

const id = z.string().regex(/^[1-9]\d*$/, 'Selecione uma opção.')
const cadastroSchema = z.object({
  tipo: tipoItem,
  bimestre: id,
  data: z.iso.date('Informe uma data válida.'),
  turma: z.string(),
  disciplina: z.string(),
  titulo: z.string().trim().max(150, 'Use até 150 caracteres.'),
}).superRefine((dados, contexto) => {
  if (dados.tipo === 'aula') {
    for (const campo of ['turma', 'disciplina'] as const) {
      if (!id.safeParse(dados[campo]).success) {
        contexto.addIssue({ code: 'custom', path: [campo], message: 'Selecione uma opção.' })
      }
    }
  }
  if (dados.tipo === 'evento' && !dados.titulo) {
    contexto.addIssue({ code: 'custom', path: ['titulo'], message: 'Informe o título do evento.' })
  }
})

const cancelamentoSchema = z.object({
  data_reposicao: z.union([z.iso.date('Informe uma data válida.'), z.literal('')]),
  bimestre_reposicao: z.string(),
}).superRefine(({ data_reposicao, bimestre_reposicao }, contexto) => {
  if (data_reposicao && !id.safeParse(bimestre_reposicao).success) {
    contexto.addIssue({ code: 'custom', path: ['bimestre_reposicao'], message: 'Selecione um bimestre.' })
  }
  if (bimestre_reposicao && !data_reposicao) {
    contexto.addIssue({ code: 'custom', path: ['data_reposicao'], message: 'Informe a data da reposição.' })
  }
})

function OpcoesBimestre({ bimestres }: { bimestres: Opcoes['bimestres'] }) {
  return <>
    <option value="">Selecione</option>
    {bimestres.map((bimestre) => (
      <option key={bimestre.id} value={bimestre.id}>{bimestre.numero}º bimestre de {bimestre.ano}</option>
    ))}
  </>
}

export function RegistrarItem({ opcoes, atualizar }: { opcoes: Opcoes; atualizar: () => Promise<void> }) {
  const { control, register, handleSubmit, resetField, reset, setError, formState: { errors, isSubmitting } } =
    useForm<z.infer<typeof cadastroSchema>>({ resolver: zodResolver(cadastroSchema), defaultValues: {
      tipo: 'dia_letivo', bimestre: '', data: '', turma: '', disciplina: '', titulo: '',
    } })
  const tipo = useWatch({ control, name: 'tipo' })
  const bimestre = useWatch({ control, name: 'bimestre' })
  const anoLetivo = opcoes.bimestres.find(({ id }) => String(id) === bimestre)?.ano_letivo
  const turmasDoAno = opcoes.turmas.filter((turma) => turma.ano_letivo === anoLetivo)
  const gravar = useMutation({ mutationFn: registrarItem, onSuccess: atualizar, networkMode: 'always', gcTime: 0 })

  const enviar = handleSubmit(async (dados) => {
    try {
      await gravar.mutateAsync({
        tipo: dados.tipo, bimestre: dados.bimestre, data: dados.data,
        ...(dados.tipo !== 'dia_letivo' && dados.turma && { turma: dados.turma }),
        ...(dados.tipo === 'aula' && { disciplina: dados.disciplina }),
        ...(dados.tipo === 'evento' && { titulo: dados.titulo }),
      })
      reset()
    } catch (erro) {
      setError('root', { message: mensagemDeErro(erro) })
    }
  })

  return (
    <section aria-labelledby="novo-item-calendario">
      <h2 id="novo-item-calendario">Cadastrar data</h2>
      {opcoes.bimestres.length === 0 ? <p>Cadastre um ano letivo e um bimestre na gestão escolar.</p> : (
        <form noValidate onSubmit={enviar}>
          <label>
            Tipo
            <select {...register('tipo', { onChange: () => { resetField('turma'); gravar.reset() } })}
              disabled={isSubmitting}>
              {tipoItem.options.map((valor) => <option key={valor} value={valor}>{nomeTipo[valor]}</option>)}
            </select>
          </label>
          <label>
            Bimestre
            <select {...register('bimestre', { onChange: () => resetField('turma') })} disabled={isSubmitting}>
              <OpcoesBimestre bimestres={opcoes.bimestres} />
            </select>
            {errors.bimestre && <span role="alert">{errors.bimestre.message}</span>}
          </label>
          <label>
            Data
            <input type="date" {...register('data')} disabled={isSubmitting} />
            {errors.data && <span role="alert">{errors.data.message}</span>}
          </label>
          {tipo !== 'dia_letivo' && (
            <label>
              Turma
              <select {...register('turma')} disabled={isSubmitting || !bimestre}>
                <option value="">{tipo === 'evento' ? 'Toda a escola' : 'Selecione'}</option>
                {turmasDoAno.map((turma) => <option key={turma.id} value={turma.id}>{turma.nome}</option>)}
              </select>
              {errors.turma && <span role="alert">{errors.turma.message}</span>}
            </label>
          )}
          {tipo === 'aula' && (
            <label>
              Disciplina
              <select {...register('disciplina')} disabled={isSubmitting}>
                <option value="">Selecione</option>
                {opcoes.disciplinas.map((disciplina) => (
                  <option key={disciplina.id} value={disciplina.id}>{disciplina.nome}</option>
                ))}
              </select>
              {errors.disciplina && <span role="alert">{errors.disciplina.message}</span>}
            </label>
          )}
          {tipo === 'evento' && (
            <label>
              Título do evento
              <input {...register('titulo')} maxLength={150} disabled={isSubmitting} />
              {errors.titulo && <span role="alert">{errors.titulo.message}</span>}
            </label>
          )}
          {errors.root && <p role="alert">{errors.root.message}</p>}
          {gravar.isSuccess && <p role="status">Data cadastrada.</p>}
          <button type="submit" disabled={isSubmitting}>{isSubmitting ? 'Salvando…' : 'Cadastrar'}</button>
        </form>
      )}
    </section>
  )
}

export function CancelarAula({ aula, opcoes, atualizar, fechar }: {
  aula: Item
  opcoes: Opcoes
  atualizar: () => Promise<void>
  fechar: () => void
}) {
  const { register, handleSubmit, setError, setFocus, formState: { errors, isSubmitting } } =
    useForm({ resolver: zodResolver(cancelamentoSchema), defaultValues: {
      data_reposicao: '', bimestre_reposicao: '',
    } })
  const gravar = useMutation({
    mutationFn: (dados: z.infer<typeof cancelamentoSchema>) => cancelarAula(
      aula.id, dados.data_reposicao ? dados : {},
    ),
    onSuccess: atualizar,
    networkMode: 'always',
    gcTime: 0,
  })

  useEffect(() => setFocus('data_reposicao'), [setFocus])

  return (
    <section aria-labelledby="cancelamento-calendario">
      <h2 id="cancelamento-calendario">{aula.cancelada ? 'Agendar reposição' : 'Cancelar ou remarcar aula'}</h2>
      <p>{aula.nome_disciplina} · {aula.nome_turma} · <time dateTime={aula.data}>
        {aula.data.split('-').reverse().join('/')}
      </time></p>
      <form noValidate onSubmit={handleSubmit(async (dados) => {
        if (aula.cancelada && !dados.data_reposicao) {
          setError('data_reposicao', { message: 'Informe a data da reposição.' })
          return
        }
        try {
          await gravar.mutateAsync(dados)
          fechar()
        } catch (erro) {
          setError('root', { message: mensagemDeErro(erro) })
        }
      })}>
        <label>
          {aula.cancelada ? 'Data da reposição' : 'Data da reposição (opcional)'}
          <input type="date" {...register('data_reposicao')} disabled={isSubmitting} />
          {errors.data_reposicao && <span role="alert">{errors.data_reposicao.message}</span>}
        </label>
        <label>
          {aula.cancelada ? 'Bimestre da reposição' : 'Bimestre da reposição (opcional)'}
          <select {...register('bimestre_reposicao')} disabled={isSubmitting}>
            <OpcoesBimestre bimestres={opcoes.bimestres.filter(({ ano }) => ano === aula.ano)} />
          </select>
          {errors.bimestre_reposicao && <span role="alert">{errors.bimestre_reposicao.message}</span>}
        </label>
        {errors.root && <p role="alert">{errors.root.message}</p>}
        <button type="submit" disabled={isSubmitting}>
          {isSubmitting ? 'Salvando…' : aula.cancelada ? 'Salvar reposição' : 'Confirmar cancelamento'}
        </button>
        <button type="button" disabled={isSubmitting} onClick={fechar}>Voltar ao calendário</button>
      </form>
    </section>
  )
}
