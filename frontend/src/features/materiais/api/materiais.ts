import { queryOptions } from '@tanstack/react-query'
import { z } from 'zod'

import { enviarJson, obterJson } from '../../../lib/http'
import { destinosSchema, materialSchema, type DadosMaterial, type Material } from '../types'

const rota = '/api/materiais/'

export function consultaMateriais(usuario: number) {
  return queryOptions({
    queryKey: ['materiais', usuario],
    queryFn: async ({ signal }) => z.array(materialSchema).parse(await obterJson(rota, signal)),
    networkMode: 'always',
    retry: false,
    gcTime: 0,
  })
}

export function consultaDestinos(usuario: number, professor: boolean) {
  return queryOptions({
    queryKey: ['materiais', usuario, 'destinos'],
    queryFn: async ({ signal }) => destinosSchema.parse(await obterJson('/api/atividades/contexto/', signal)),
    enabled: professor,
    networkMode: 'always',
    retry: false,
    gcTime: 0,
  })
}

export async function publicarMaterial(dados: DadosMaterial, turma: number, disciplina: number) {
  return materialSchema.parse(await enviarJson(rota, 'POST', { ...dados, turma, disciplina }))
}

export async function atualizarMaterial(dados: DadosMaterial, { id, versao }: Pick<Material, 'id' | 'versao'>) {
  return materialSchema.parse(await enviarJson(`${rota}${id}/`, 'PATCH', { ...dados, versao }))
}
