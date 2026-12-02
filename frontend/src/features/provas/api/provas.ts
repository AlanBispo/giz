import { queryOptions } from '@tanstack/react-query'

import { enviarJson, obterJson } from '../../../lib/http'
import { type DadosProva, envioSchema, provaDoAlunoSchema, provaDoProfessorSchema } from '../types'

const base = (publicacao: string) => `/api/provas/${publicacao}/`

export function consultaProvaDoProfessor(usuario: number, publicacao: string) {
  return queryOptions({
    queryKey: ['provas', usuario, publicacao, 'professor'],
    queryFn: async ({ signal }) => provaDoProfessorSchema.parse(await obterJson(base(publicacao), signal)),
    retry: false, gcTime: 0, networkMode: 'always', refetchOnWindowFocus: false, refetchOnReconnect: false,
  })
}

export function consultaMinhaProva(usuario: number, publicacao: string) {
  return queryOptions({
    queryKey: ['provas', usuario, publicacao, 'aluno'],
    queryFn: async ({ signal }) => provaDoAlunoSchema.parse(await obterJson(`${base(publicacao)}minha/`, signal)),
    retry: false, gcTime: 0, networkMode: 'always', refetchOnWindowFocus: false, refetchOnReconnect: false,
  })
}

export async function salvarProva(publicacao: string, dados: DadosProva) {
  return provaDoProfessorSchema.parse(await enviarJson(base(publicacao), 'POST', dados))
}

export async function corrigirEnvio(
  publicacao: string, envio: number, versao: number, pontos: { questao: number; pontos: string }[],
) {
  return provaDoProfessorSchema.parse(await enviarJson(`${base(publicacao)}envios/${envio}/`, 'PATCH', { versao, pontos }))
}

export async function enviarProva(publicacao: string, respostas: { questao: number; texto: string }[]) {
  return envioSchema.parse(await enviarJson(`${base(publicacao)}minha/`, 'POST', { respostas }))
}
