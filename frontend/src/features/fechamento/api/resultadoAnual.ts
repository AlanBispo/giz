import { queryOptions } from '@tanstack/react-query'
import { z } from 'zod'

import { enviarJson, obterJson } from '../../../lib/http'
import { apuracaoSchema } from '../../../lib/resultadoAnual'

const base = '/api/resultado-anual/'
const apuracoesSchema = z.array(apuracaoSchema)
const turmasSchema = z.array(z.object({ id: z.number().int(), nome: z.string(), ano: z.number().int() }))
const vinculosSchema = z.array(z.object({
  id: z.number().int(), nome_turma: z.string(), nome_disciplina: z.string(),
}))

function consulta<T>(usuario: number, rota: string, schema: z.ZodType<T>) {
  return queryOptions({
    queryKey: ['resultado-anual', usuario, rota],
    queryFn: async ({ signal }) => schema.parse(await obterJson(rota, signal)),
    retry: false, gcTime: 0, networkMode: 'always',
  })
}

export const consultaTurmas = (usuario: number) => consulta(usuario, '/api/escola/turmas/', turmasSchema)
export const consultaVinculos = (usuario: number) => consulta(usuario, '/api/frequencia/vinculos/', vinculosSchema)
export const consultaMeuResultado = (usuario: number) => consulta(usuario, `${base}meu/`, apuracoesSchema)
export const consultaApuracaoDaTurma = (usuario: number, turma: string) =>
  consulta(usuario, `${base}turmas/${turma}/`, apuracoesSchema)
export const consultaRecuperacao = (usuario: number, vinculo: string) =>
  consulta(usuario, `${base}recuperacao/${vinculo}/`, apuracoesSchema)

export async function fecharTurma(turma: string) {
  return apuracoesSchema.parse(await enviarJson(`${base}turmas/${turma}/fechar/`, 'POST'))
}

export async function registrarRecuperacao(vinculo: string, aluno: number, nota: string) {
  return apuracaoSchema.parse(await enviarJson(`${base}recuperacao/${vinculo}/`, 'POST', { aluno, nota }))
}
