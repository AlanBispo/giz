import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm, useWatch } from 'react-hook-form'
import { z } from 'zod'

import { mensagemDeErro } from '../../../lib/http'
import { consultaCadastro, transferirAluno } from '../api/escola'

const id = z.string().regex(/^[1-9]\d*$/, 'Selecione uma opção.')
const schema = z.object({
  origem: id,
  destino: id,
  vigencia: z.iso.date('Informe uma data válida.'),
})
type Dados = z.infer<typeof schema>

export function Transferencia() {
  const matriculas = useQuery(consultaCadastro('matriculas'))
  const turmas = useQuery(consultaCadastro('turmas'))
  const cliente = useQueryClient()
  const { control, register, handleSubmit, reset, resetField, setError, formState: { errors, isSubmitting } } =
    useForm<Dados>({
      resolver: zodResolver(schema),
      defaultValues: { origem: '', destino: '', vigencia: '' },
    })
  const origem = useWatch({ control, name: 'origem' })
  const abertas = matriculas.data?.filter((matricula) => matricula.fim === null) ?? []
  const selecionada = abertas.find((matricula) => String(matricula.id) === origem)
  const turmaOrigem = turmas.data?.find((turma) => turma.id === selecionada?.turma)
  const destinos = turmaOrigem
    ? turmas.data?.filter((turma) => turma.id !== turmaOrigem.id && turma.ano_letivo === turmaOrigem.ano_letivo) ?? []
    : []
  const gravar = useMutation({
    mutationFn: transferirAluno,
    onSuccess: () => cliente.invalidateQueries({ queryKey: consultaCadastro('matriculas').queryKey }),
    networkMode: 'always',
    gcTime: 0,
  })

  async function enviar(dados: Dados) {
    try {
      await gravar.mutateAsync(dados)
      reset()
    } catch (erro) {
      setError('root', { message: mensagemDeErro(erro) })
    }
  }

  return (
    <section>
      <h2>Transferir aluno</h2>
      {matriculas.isPending || turmas.isPending ? <p role="status">Carregando matrículas e turmas…</p>
        : matriculas.isError || turmas.isError ? (
          <>
            <p role="alert">Não foi possível carregar as matrículas e turmas.</p>
            <button type="button" onClick={() => void Promise.all([matriculas.refetch(), turmas.refetch()])}>
              Tentar novamente
            </button>
          </>
        ) : (
          <form noValidate onSubmit={handleSubmit(enviar)}>
            <label>
              Aluno e turma de origem
              <select {...register('origem', { onChange: () => { resetField('destino'); gravar.reset() } })}
                disabled={isSubmitting || abertas.length === 0}>
                <option value="">{abertas.length ? 'Selecione' : 'Nenhuma matrícula aberta'}</option>
                {abertas.map((matricula) => (
                  <option key={matricula.id} value={matricula.id}>
                    {matricula.nome_aluno} — {matricula.nome_turma}
                    {' — '}{matricula.email_aluno || `Matrícula ${matricula.id}`}
                  </option>
                ))}
              </select>
              {errors.origem && <span role="alert">{errors.origem.message}</span>}
            </label>
            <label>
              Turma de destino
              <select {...register('destino')} disabled={isSubmitting || destinos.length === 0}>
                <option value="">{selecionada && !destinos.length ? 'Nenhuma outra turma no ano letivo' : 'Selecione'}</option>
                {destinos.map((turma) => (
                  <option key={turma.id} value={turma.id}>{turma.nome} ({turma.ano})</option>
                ))}
              </select>
              {errors.destino && <span role="alert">{errors.destino.message}</span>}
            </label>
            <label>
              Data de vigência
              <input type="date" {...register('vigencia')} disabled={isSubmitting} />
              {errors.vigencia && <span role="alert">{errors.vigencia.message}</span>}
            </label>
            {errors.root && <p role="alert">{errors.root.message}</p>}
            {gravar.isSuccess && <p role="status">Transferência registrada.</p>}
            <button type="submit" disabled={isSubmitting || destinos.length === 0}>
              {isSubmitting ? 'Salvando…' : 'Transferir'}
            </button>
          </form>
        )}
    </section>
  )
}
