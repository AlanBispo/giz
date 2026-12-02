import { queryOptions } from '@tanstack/react-query'
import type { z } from 'zod'

import { obterJson } from '../../../lib/http'
import { alunosSchema, ataSchema, fichaSchema, historicoSchema, turmasSchema } from '../types'

function consulta<T>(usuario: number, rota: string, schema: z.ZodType<T>) {
  return queryOptions({
    queryKey: ['secretaria', usuario, rota],
    queryFn: async ({ signal }) => schema.parse(await obterJson(rota, signal)),
    retry: false, gcTime: 0, networkMode: 'always',
  })
}

export const consultaTurmas = (usuario: number) => consulta(usuario, '/api/escola/turmas/', turmasSchema)
export const consultaAlunos = (usuario: number, turma: string) =>
  consulta(usuario, `/api/boletim/turmas/${turma}/alunos/`, alunosSchema)
export const consultaFicha = (usuario: number, aluno: string, ano: number) =>
  consulta(usuario, `/api/secretaria/alunos/${aluno}/ficha/${ano}/`, fichaSchema)
export const consultaAta = (usuario: number, turma: string) =>
  consulta(usuario, `/api/secretaria/turmas/${turma}/ata/`, ataSchema)

export function consultaHistorico(usuario: number, aluno: string, periodo: { de: string; ate: string }) {
  const parametros = new URLSearchParams(Object.entries(periodo).filter(([, valor]) => valor))
  const filtro = parametros.size ? `?${parametros}` : ''
  return consulta(usuario, `/api/secretaria/alunos/${aluno}/historico/${filtro}`, historicoSchema)
}
