import { queryOptions } from '@tanstack/react-query'

import { enviarJson, obterJson } from '../../../lib/http'
import { itensSchema, opcoesSchema, type Item } from '../types'

export function consultaCalendario(usuario: number) {
  return queryOptions({
    queryKey: ['calendario', usuario, 'itens'],
    queryFn: async ({ signal }) => itensSchema.parse(await obterJson('/api/calendario/', signal)),
    networkMode: 'always',
    retry: false,
    gcTime: 0,
  })
}

export function consultaOpcoesCalendario(usuario: number) {
  return queryOptions({
    queryKey: ['calendario', usuario, 'opcoes'],
    queryFn: async ({ signal }) => opcoesSchema.parse(await obterJson('/api/calendario/opcoes/', signal)),
    networkMode: 'always',
    retry: false,
    gcTime: 0,
  })
}

export async function registrarItem(dados: {
  tipo: Item['tipo']
  bimestre: string
  data: string
  turma?: string
  disciplina?: string
  titulo?: string
}): Promise<void> {
  await enviarJson('/api/calendario/', 'POST', dados)
}

export async function cancelarAula(id: number, dados: {
  data_reposicao?: string
  bimestre_reposicao?: string
}): Promise<void> {
  await enviarJson(`/api/calendario/${id}/cancelamento/`, 'POST', dados)
}
