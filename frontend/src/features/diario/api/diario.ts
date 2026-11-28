import { queryOptions } from '@tanstack/react-query'
import { z } from 'zod'

import { enviarJson, obterJson } from '../../../lib/http'

const id = z.number().int()
const aulaSchema = z.object({
  id, turma: id, disciplina: id, vinculo: id.nullable(), ano: id,
  nome_turma: z.string(), nome_disciplina: z.string(), data: z.iso.date(),
  conteudo: z.string(), versao: z.number().int(), cancelada: z.boolean(),
  tem_chamada: z.boolean(), tem_faltas: z.boolean(),
})

export type AulaDiario = z.infer<typeof aulaSchema>

const diarioSchema = z.object({
  results: z.array(aulaSchema),
  next: z.string().nullable(),
  previous: z.string().nullable(),
  opcoes: z.array(z.object({
    turma_id: id, turma__nome: z.string(), turma__ano_letivo__ano: id,
    disciplina_id: id, disciplina__nome: z.string(),
  })),
})

export function consultaDiario(usuario: number, filtros: Record<string, string>, pagina: number) {
  const parametros = new URLSearchParams(Object.entries(filtros).filter(([, valor]) => valor))
  parametros.set('page', String(pagina))
  return queryOptions({
    queryKey: ['diario', usuario, filtros, pagina],
    queryFn: async ({ signal }) => diarioSchema.parse(await obterJson(`/api/diario/?${parametros}`, signal)),
    networkMode: 'always', retry: false, gcTime: 0,
  })
}

export async function salvarConteudo(aula: AulaDiario, conteudo: string): Promise<void> {
  await enviarJson(`/api/diario/${aula.id}/`, 'PATCH', { conteudo, versao: aula.versao })
}
