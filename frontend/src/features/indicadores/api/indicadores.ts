import { queryOptions } from '@tanstack/react-query'
import type { z } from 'zod'

import { obterJson } from '../../../lib/http'
import { bimestresSchema, painelSchema, turmasSchema } from '../types'

function consulta<T>(usuario: number, rota: string, schema: z.ZodType<T>) {
  return queryOptions({
    queryKey: ['indicadores', usuario, rota],
    queryFn: async ({ signal }) => schema.parse(await obterJson(rota, signal)),
    retry: false, gcTime: 0, networkMode: 'always',
  })
}

export const consultaTurmas = (usuario: number) => consulta(usuario, '/api/escola/turmas/', turmasSchema)
export const consultaBimestres = (usuario: number) => consulta(usuario, '/api/escola/bimestres/', bimestresSchema)
export const consultaIndicadores = (usuario: number, turma: string, bimestre: string) =>
  consulta(usuario, `/api/indicadores/turmas/${turma}/${bimestre ? `?bimestre=${bimestre}` : ''}`, painelSchema)
