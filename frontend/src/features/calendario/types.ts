import { z } from 'zod'

export const tipoItem = z.enum(['dia_letivo', 'evento', 'aula'])
export const nomeTipo = {
  dia_letivo: 'Dia letivo',
  evento: 'Evento',
  aula: 'Aula prevista',
} satisfies Record<z.infer<typeof tipoItem>, string>

const itemSchema = z.object({
  id: z.number().int(),
  tipo: tipoItem,
  data: z.iso.date(),
  ano: z.number().int(),
  numero_bimestre: z.number().int(),
  nome_turma: z.string().nullable(),
  nome_disciplina: z.string().nullable(),
  titulo: z.string(),
  cancelada: z.boolean(),
  eh_reposicao: z.boolean(),
  data_original: z.iso.date().nullable(),
  reposicao_em: z.iso.date().nullable(),
  reposicao_cancelada: z.boolean(),
  chamada_registrada: z.boolean(),
})
export const itensSchema = z.array(itemSchema)
export type Item = z.infer<typeof itemSchema>

const id = z.number().int()
export const opcoesSchema = z.object({
  bimestres: z.array(z.object({ id, ano: z.number().int(), ano_letivo: id, numero: z.number().int() })),
  turmas: z.array(z.object({ id, ano_letivo: id, nome: z.string() })),
  disciplinas: z.array(z.object({ id, nome: z.string() })),
})
export type Opcoes = z.infer<typeof opcoesSchema>
