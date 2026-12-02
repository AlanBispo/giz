import { z } from 'zod'

export const opcoesSchema = z.array(z.object({ id: z.number().int(), nome: z.string() }).passthrough())
export const turmasSchema = z.array(z.object({ id: z.number().int(), nome: z.string(), ano: z.number().int() }))
export const pessoasSchema = z.array(z.object({ id: z.number().int(), nome: z.string(), perfil: z.string() }))

const itemSchema = z.object({
  data: z.string(),
  turma_id: z.number().int(),
  turma: z.string(),
  disciplina_id: z.number().int(),
  disciplina: z.string(),
  professores: z.array(z.string()),
  esperadas: z.number().int(),
})

export const painelSchema = z.object({
  hoje: z.string(),
  dias_lancamento_notas: z.number().int(),
  chamadas: z.array(itemSchema.extend({
    aula_id: z.number().int(),
    reposicao_de: z.string().nullable(),
    registradas: z.number().int(),
    situacao: z.enum(['ausente', 'incompleta']),
  })),
  notas: z.array(itemSchema.extend({
    publicacao_id: z.number().int(),
    titulo: z.string(),
    tipo: z.enum(['atividade', 'prova']),
    prazo_lancamento: z.string(),
    bimestre: z.number().int(),
    lancadas: z.number().int(),
  })),
})

export type Filtros = { turma: string; disciplina: string; professor: string; de: string; ate: string }
export type Painel = z.infer<typeof painelSchema>
