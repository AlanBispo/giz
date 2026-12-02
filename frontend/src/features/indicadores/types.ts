import { z } from 'zod'

const percentual = z.string().nullable()
const situacao = z.enum(['sem_dados', 'parcial', 'completo'])

export const turmasSchema = z.array(z.object({ id: z.number().int(), nome: z.string(), ano: z.number().int() }))
export const bimestresSchema = z.array(z.object({ id: z.number().int(), numero: z.number().int(), ano: z.number().int() }))

const indicadoresSchema = z.object({
  desempenho: z.object({
    notas_lancadas: z.number().int(),
    notas_esperadas: z.number().int(),
    cobertura: percentual,
    pontos_obtidos: z.string(),
    pontos_possiveis: z.string(),
    aproveitamento: percentual,
    situacao,
  }),
  frequencia: z.object({
    aulas: z.number().int(),
    marcacoes_registradas: z.number().int(),
    marcacoes_esperadas: z.number().int(),
    cobertura: percentual,
    presencas: z.number().int(),
    faltas: z.number().int(),
    taxa_presenca: percentual,
    situacao,
  }),
})

export const painelSchema = z.object({
  turma: z.string(),
  ano: z.number().int(),
  bimestre: z.number().int().nullable(),
  hoje: z.string(),
  disciplinas: z.array(indicadoresSchema.extend({ disciplina_id: z.number().int(), disciplina: z.string() })),
  turma_toda: indicadoresSchema,
})

export type Indicadores = z.infer<typeof indicadoresSchema>
export type Situacao = z.infer<typeof situacao>
