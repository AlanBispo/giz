import { z } from 'zod'

export const apuracaoSchema = z.object({
  aluno_id: z.number().int(),
  aluno: z.string(),
  disciplina_id: z.number().int(),
  disciplina: z.string(),
  ano: z.number().int(),
  notas: z.array(z.object({ bimestre: z.number().int(), nota: z.string().nullable() })),
  pendencias: z.array(z.string()),
  media_anual: z.string().nullable(),
  recuperacao: z.string().nullable(),
  nota_final: z.string().nullable(),
  frequencia: z.string().nullable(),
  resultado: z.enum(['aprovado', 'aprovado_recuperacao', 'reprovado', 'reprovado_frequencia', 'pendente']),
  recuperavel: z.boolean(),
  fechado_em: z.string().nullable(),
  fechado_por: z.string().nullable(),
  regra: z.object({ descricao: z.string(), media_minima: z.string(), frequencia_minima: z.string() }).nullable(),
})

export type Apuracao = z.infer<typeof apuracaoSchema>
