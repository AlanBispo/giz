import { queryOptions } from '@tanstack/react-query'
import { z } from 'zod'

import { enviarJson, obterJson } from '../../../lib/http'

const base = '/api/avisos/'
const resumoSchema = z.object({
  id: z.number().int(), titulo: z.string(), data: z.iso.date(),
  geral: z.boolean(), nomes_turmas: z.array(z.string()),
})
const avisoSchema = resumoSchema.extend({ mensagem: z.string() })
export type ResumoAviso = z.infer<typeof resumoSchema>
const turmaSchema = z.object({ id: z.number().int(), nome: z.string(), ano: z.number().int() })
export type Turma = z.infer<typeof turmaSchema>

function consulta<T>(usuario: number, rota: string, schema: z.ZodType<T>) {
  return queryOptions({
    queryKey: ['avisos', usuario, rota],
    queryFn: async ({ signal }) => schema.parse(await obterJson(rota, signal)),
    retry: false, gcTime: 0, networkMode: 'always',
  })
}

export const consultaAvisos = (usuario: number) => ({
  ...consulta(usuario, base, z.array(resumoSchema)), refetchInterval: 30_000,
})
export const consultaAviso = (usuario: number, id: number) => ({
  ...consulta(usuario, `${base}${id}/`, avisoSchema), refetchInterval: 30_000,
})
export const consultaTurmas = (usuario: number) =>
  consulta(usuario, '/api/escola/turmas/', z.array(turmaSchema))

export async function publicarAviso(dados: {
  titulo: string; mensagem: string; data: string; geral: boolean; turmas: string[]
}): Promise<void> {
  await enviarJson(base, 'POST', dados)
}
