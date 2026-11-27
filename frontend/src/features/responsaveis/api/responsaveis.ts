import { queryOptions } from '@tanstack/react-query'
import { z } from 'zod'

import { boletimIndividualSchema } from '../../../lib/boletim'
import { enviarJson, obterJson } from '../../../lib/http'
import { apuracaoSchema } from '../../../lib/resultadoAnual'

export const area = z.enum(['boletim', 'notas', 'frequencia', 'atividades', 'avisos'])
export const nomeArea = {
  boletim: 'Boletim', notas: 'Notas', frequencia: 'Frequência', atividades: 'Atividades e entregas', avisos: 'Avisos',
} satisfies Record<z.infer<typeof area>, string>
const id = z.number().int()
const pessoa = z.object({ id, nome: z.string(), email: z.string() })
const aluno = pessoa.extend({ data_nascimento: z.iso.date().nullable() })
const vinculo = z.object({
  id, aluno, responsavel: pessoa, bloqueios: z.array(area),
  referencia_identidade: z.string(), referencia_comprovacao: z.string(),
  nome_conferente: z.string(), conferido_em: z.string(), encerrado_em: z.string().nullable(),
  referencia_restricao: z.string(), restricao_em: z.string().nullable(), fundamento_continuidade: z.string(),
  revisado_em: z.string().nullable(), exige_revisao: z.boolean(),
})
export type Vinculo = z.infer<typeof vinculo>
export type Aluno = z.infer<typeof aluno>

const gestao = z.object({ alunos: z.array(aluno), responsaveis: z.array(pessoa), vinculos: z.array(vinculo) })
const atividade = z.object({
  id, titulo: z.string(), tipo: z.enum(['atividade', 'prova']), nome_turma: z.string(),
  nome_disciplina: z.string(), data: z.iso.date(), prazo_entrega: z.iso.date().nullable(),
  enviada_em: z.string().nullable(), corrigida: z.boolean(), descricao: z.string(),
})
const boletim = boletimIndividualSchema.omit({ frequencia: true })
const nota = z.object({
  id, valor: z.string(), publicacao: atividade.pick({ titulo: true, tipo: true, nome_turma: true, nome_disciplina: true, data: true }),
})
const frequencia = z.object({ id, turma: z.string(), disciplina: z.string(), data: z.iso.date(), presente: z.boolean() })
const acompanhamento = z.object({
  aluno: pessoa.pick({ id: true, nome: true }),
  boletim: boletim.nullable().optional(),
  resultado_anual: z.array(apuracaoSchema).optional(),
  notas: z.array(nota).optional(),
  frequencia: z.array(frequencia).optional(),
  atividades: z.array(atividade).optional(),
})

const base = '/api/responsaveis/'
function consulta<T>(usuario: number, caminho: string, esquema: z.ZodType<T>) {
  return queryOptions({
    queryKey: ['responsaveis', usuario, caminho],
    queryFn: async ({ signal }) => esquema.parse(await obterJson(base + caminho, signal)),
    retry: false, gcTime: 0, networkMode: 'always',
  })
}

export const consultaGestao = (usuario: number) => consulta(usuario, 'gestao/', gestao)
export const consultaAlunos = (usuario: number) => ({
  ...consulta(usuario, 'alunos/', z.array(pessoa.pick({ id: true, nome: true }).extend({ areas: z.array(area) }))),
  refetchInterval: 30_000,
})
export function consultaAcompanhamento(usuario: number, aluno: string, areas: string[]) {
  const opcoes = consulta(usuario, `alunos/${aluno}/`, acompanhamento)
  return { ...opcoes, queryKey: [...opcoes.queryKey, areas.join(',')], enabled: Boolean(aluno), refetchInterval: 30_000 }
}

export async function cadastrarResponsavel(dados: { nome: string; email: string; senha: string }): Promise<void> {
  await enviarJson(base + 'gestao/contas/', 'POST', dados)
}

export async function habilitarVinculo(dados: Record<string, string>): Promise<void> {
  await enviarJson(base + 'gestao/', 'POST', dados)
}

export async function atualizarVinculo({
  id, dados,
}: { id: number; dados: { acao: string; bloqueios?: string[]; referencia_restricao?: string; restricao_base?: string | null; fundamento_continuidade?: string } }): Promise<void> {
  await enviarJson(`${base}gestao/${id}/`, 'PATCH', dados)
}
