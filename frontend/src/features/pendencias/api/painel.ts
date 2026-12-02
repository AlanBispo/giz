import { queryOptions } from '@tanstack/react-query'
import type { z } from 'zod'

import { obterJson } from '../../../lib/http'
import { type Filtros, opcoesSchema, painelSchema, turmasSchema, vinculosSchema } from '../types'

function consulta<T>(usuario: number, rota: string, schema: z.ZodType<T>) {
  return queryOptions({
    queryKey: ['pendencias', usuario, rota],
    queryFn: async ({ signal }) => schema.parse(await obterJson(rota, signal)),
    retry: false, gcTime: 0, networkMode: 'always',
  })
}

export const consultaTurmas = (usuario: number) => consulta(usuario, '/api/escola/turmas/', turmasSchema)
export const consultaDisciplinas = (usuario: number) => consulta(usuario, '/api/escola/disciplinas/', opcoesSchema)
export const consultaVinculos = (usuario: number) => consulta(usuario, '/api/escola/vinculos/', vinculosSchema)

export function consultaPainel(usuario: number, filtros: Filtros) {
  const parametros = new URLSearchParams(Object.entries(filtros).filter(([, valor]) => valor))
  return consulta(usuario, `/api/pendencias/${parametros.size ? `?${parametros}` : ''}`, painelSchema)
}
