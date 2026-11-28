import { z } from 'zod'

export const urlMaterialSchema = z.url({ error: 'Informe um link válido.' })
  .regex(/^https?:\/\//i, 'Use um link HTTP ou HTTPS.')
  .refine((url) => !/[\\\s\p{C}]/u.test(url), 'Informe um link válido.')

export const materialSchema = z.object({
  id: z.number().int(),
  versao: z.number().int(),
  nome_turma: z.string(),
  nome_disciplina: z.string(),
  titulo: z.string(),
  descricao: z.string(),
  url: z.string(),
})

export const destinosSchema = z.array(z.object({
  turma: z.number().int(),
  disciplina: z.number().int(),
  nome_turma: z.string(),
  nome_disciplina: z.string(),
}))

export type Material = z.infer<typeof materialSchema>
export type Destino = z.infer<typeof destinosSchema>[number]
export type DadosMaterial = Pick<Material, 'titulo' | 'descricao' | 'url'>
