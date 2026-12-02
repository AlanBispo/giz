import { z } from 'zod'

const dataHora = z.iso.datetime({ offset: true })

const publicacaoSchema = z.object({
  id: z.number().int(),
  titulo: z.string(),
  valor: z.string(),
  versao: z.number().int(),
  nome_turma: z.string(),
  nome_disciplina: z.string(),
  numero_bimestre: z.number().int(),
})

const questaoSchema = z.object({
  id: z.number().int(),
  ordem: z.number().int(),
  enunciado: z.string(),
  valor: z.string(),
})

const respostaSchema = z.object({ questao: z.number().int(), texto: z.string(), pontos: z.string().nullable() })

export const envioSchema = z.object({ enviada_em: dataHora, respostas: z.array(respostaSchema) })

export const provaDoProfessorSchema = z.object({
  publicacao: publicacaoSchema,
  prova: z.object({ abre_em: dataHora, fecha_em: dataHora, questoes: z.array(questaoSchema) }).nullable(),
  envios: z.array(envioSchema.extend({ id: z.number().int(), aluno: z.string(), nota: z.string().nullable() })),
})

export const provaDoAlunoSchema = z.object({
  publicacao: publicacaoSchema,
  abre_em: dataHora,
  fecha_em: dataHora,
  questoes: z.array(questaoSchema),
  envio: envioSchema.nullable(),
  nota: z.string().nullable(),
  pode_enviar: z.boolean(),
})

export type ProvaDoProfessor = z.infer<typeof provaDoProfessorSchema>
export type ProvaDoAluno = z.infer<typeof provaDoAlunoSchema>
export type Questao = z.infer<typeof questaoSchema>
export type EnvioRecebido = ProvaDoProfessor['envios'][number]
export type DadosProva = { abre_em: string; fecha_em: string; questoes: { enunciado: string; valor: string }[] }
