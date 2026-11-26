import { z } from 'zod'

export const turmasSchema = z.array(z.object({
  id: z.number().int(),
  nome: z.string(),
  ano: z.number().int(),
}))

const linhaSchema = z.object({
  matricula: z.number().int(),
  aluno: z.string(),
  turma: z.string(),
  inicio: z.iso.date().nullable(),
  fim: z.iso.date().nullable(),
  ano: z.number().int(),
  disciplina: z.string(),
  bimestre: z.number().int(),
  atividades: z.string().nullable(),
  prova: z.string().nullable(),
  nota: z.string(),
  situacao: z.enum(['aprovado', 'abaixo_da_media']),
})

const frequenciaSchema = z.object({
  id: z.number().int(),
  turma: z.string(),
  disciplina: z.string(),
  data: z.iso.date(),
  presente: z.boolean(),
})

export const boletimSchema = z.object({
  media_minima: z.string(),
  linhas: z.array(linhaSchema),
  frequencia: z.array(frequenciaSchema).optional(),
})
