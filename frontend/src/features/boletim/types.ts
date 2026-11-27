import { z } from 'zod'

export const turmasSchema = z.array(z.object({
  id: z.number().int(),
  nome: z.string(),
  ano: z.number().int(),
}))

export const alunosSchema = z.array(z.object({
  id: z.number().int(),
  nome: z.string(),
  email: z.string(),
}))
