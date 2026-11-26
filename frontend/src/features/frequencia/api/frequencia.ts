import { queryOptions } from '@tanstack/react-query'
import type { z } from 'zod'

import { enviarJson, obterJson } from '../../../lib/http'
import {
  chamadaSchema, faltasSchema, frequenciaTurmaSchema, turmasSchema, vinculosSchema,
  type Marcacao,
} from '../types'

function consulta<T>(usuario: number, rota: string, schema: z.ZodType<T>) {
  return queryOptions({
    queryKey: ['frequencia', usuario, rota],
    queryFn: async ({ signal }) => schema.parse(await obterJson(rota, signal)),
    networkMode: 'always',
    retry: false,
    gcTime: 0,
  })
}

const rotaChamada = (vinculo: string, data: string) => `/api/frequencia/chamadas/${vinculo}/${data}/`

export const consultaVinculos = (usuario: number) =>
  consulta(usuario, '/api/frequencia/vinculos/', vinculosSchema)

export const consultaTurmas = (usuario: number) =>
  consulta(usuario, '/api/escola/turmas/', turmasSchema)

export const consultaFaltas = (usuario: number) =>
  consulta(usuario, '/api/frequencia/minhas-faltas/', faltasSchema)

export const consultaFrequencia = (usuario: number, turma: string) =>
  consulta(usuario, `/api/frequencia/turmas/${turma}/`, frequenciaTurmaSchema)

export const consultaChamada = (usuario: number, vinculo: string, data: string) => queryOptions({
  ...consulta(usuario, rotaChamada(vinculo, data), chamadaSchema),
  refetchOnWindowFocus: false,
  refetchOnReconnect: false,
})

export async function salvarChamada(
  vinculo: string, data: string, versao: number, marcacoes: Marcacao[],
) {
  return chamadaSchema.parse(await enviarJson(rotaChamada(vinculo, data), 'PATCH', { versao, marcacoes }))
}
