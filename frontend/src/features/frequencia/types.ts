import { z } from 'zod'

export const turmasSchema = z.array(z.object({
  id: z.number().int(),
  nome: z.string(),
  ano: z.number().int(),
}))

export const vinculosSchema = z.array(z.object({
  id: z.number().int(),
  nome_turma: z.string(),
  nome_disciplina: z.string(),
}))

export const chamadaSchema = z.object({
  versao: z.number().int(),
  aula_cancelada: z.boolean(),
  alunos: z.array(z.object({
    matricula: z.number().int(),
    nome: z.string(),
    presente: z.boolean().nullable(),
  })),
})
export type Chamada = z.infer<typeof chamadaSchema>

const faltaSchema = z.object({
  id: z.number().int(),
  turma: z.string(),
  disciplina: z.string(),
  data: z.iso.date(),
})
export const faltasSchema = z.array(faltaSchema)
export const frequenciaTurmaSchema = z.array(faltaSchema.extend({
  aluno: z.string(),
  matricula: z.number().int(),
  presente: z.boolean(),
}))

export type Marcacao = { matricula: number; presente: boolean }
