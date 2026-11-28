import { queryOptions } from '@tanstack/react-query'

import { obterJson } from '../../../lib/http'
import { boletimIndividualSchema, boletimSchema } from '../../../lib/boletim'
import { alunosSchema, turmasSchema } from '../types'

export function consultaTurmas(usuario: number) {
  return queryOptions({
    queryKey: ['boletim', usuario, 'turmas'],
    queryFn: async ({ signal }) => turmasSchema.parse(await obterJson('/api/escola/turmas/', signal)),
    retry: false,
    networkMode: 'always',
    gcTime: 0,
  })
}

export function consultaBoletimDaTurma(usuario: number, turma: string) {
  return queryOptions({
    queryKey: ['boletim', usuario, 'turma', turma],
    queryFn: async ({ signal }) => boletimSchema.parse(await obterJson(`/api/boletim/turmas/${turma}/`, signal)),
    retry: false, networkMode: 'always', gcTime: 0,
  })
}

export function consultaAlunosDaTurma(usuario: number, turma: string) {
  return queryOptions({
    queryKey: ['boletim', usuario, 'alunos', turma],
    queryFn: async ({ signal }) => alunosSchema.parse(await obterJson(`/api/boletim/turmas/${turma}/alunos/`, signal)),
    retry: false, networkMode: 'always', gcTime: 0,
  })
}

export function consultaBoletimIndividual(usuario: number, selecao?: { turma: string; aluno: string }) {
  const caminho = selecao
    ? `/api/boletim/turmas/${selecao.turma}/alunos/${selecao.aluno}/` : '/api/boletim/meu/'
  return queryOptions({
    queryKey: ['boletim', usuario, 'individual', caminho],
    queryFn: async ({ signal }) => boletimIndividualSchema.parse(await obterJson(caminho, signal)),
    retry: false, networkMode: 'always', gcTime: 0,
  })
}
