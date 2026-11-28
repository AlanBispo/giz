import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { z } from 'zod'

import { mensagemDeErro } from '../../../lib/http'
import { consultaPublicacoes, entregarAtividade } from '../api/publicacoes'
import type { Publicacao } from '../types'

const schema = z.object({ resposta: z.string().trim().min(1, 'Escreva sua resposta.').max(5000) })
const dataHora = new Intl.DateTimeFormat('pt-BR', {
  dateStyle: 'short', timeStyle: 'short', timeZone: 'America/Sao_Paulo',
})

export function MinhaEntrega({ item, usuario }: { item: Publicacao; usuario: number }) {
  const cliente = useQueryClient()
  const { register, handleSubmit, reset, setError, formState: { errors, isSubmitting } } = useForm({
    resolver: zodResolver(schema), defaultValues: { resposta: '' },
  })
  const entregar = useMutation({
    mutationFn: (resposta: string) => entregarAtividade(item.id, resposta),
    onSuccess: async ({ enviada_em, resposta }) => {
      const { queryKey } = consultaPublicacoes(usuario)
      await cliente.cancelQueries({ queryKey, exact: true })
      cliente.setQueryData(queryKey, (lista) => lista?.map((publicacao) => publicacao.id === item.id
        ? { ...publicacao, enviada_em, resposta_enviada: resposta, pode_entregar: false }
        : publicacao))
    },
    networkMode: 'always', gcTime: 0,
  })

  if (!item.prazo_entrega) {
    return item.nota_aluno !== null ? <p>Nota: {item.nota_aluno.replace('.', ',')}</p> : null
  }

  return (
    <section aria-label={`Entrega de ${item.titulo}`}>
      <p>Prazo de entrega: <time dateTime={item.prazo_entrega}>
        {item.prazo_entrega.split('-').reverse().join('/')}
      </time></p>
      <p role="status">{item.nota_aluno !== null
        ? `Corrigida · Nota: ${item.nota_aluno.replace('.', ',')}`
        : item.enviada_em ? 'Entregue, aguardando correção' : 'Pendente'}</p>
      {item.enviada_em && (
        <>
          <p>Enviada em <time dateTime={item.enviada_em}>{dataHora.format(new Date(item.enviada_em))}</time></p>
          <details><summary>Minha resposta</summary><p className="descricao-publicacao">{item.resposta_enviada}</p></details>
        </>
      )}
      {item.pode_entregar && (
        <form noValidate onSubmit={handleSubmit(async ({ resposta }) => {
          try {
            await entregar.mutateAsync(resposta)
            reset()
          } catch (erro) {
            setError('root', { message: mensagemDeErro(erro) })
          }
        })}>
          <label>Sua resposta
            <textarea {...register('resposta')} rows={4} maxLength={5000} disabled={isSubmitting} />
          </label>
          <p>O envio é único e pode ser feito até o fim do dia do prazo, no horário de São Paulo.</p>
          {errors.resposta && <p role="alert">{errors.resposta.message}</p>}
          {errors.root && <p role="alert">{errors.root.message}</p>}
          <button type="submit" disabled={isSubmitting}>{isSubmitting ? 'Enviando…' : 'Entregar atividade'}</button>
        </form>
      )}
      {!item.pode_entregar && !item.enviada_em && item.nota_aluno === null && <p>Envio indisponível.</p>}
    </section>
  )
}
