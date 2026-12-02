import { z } from 'zod'

const decimal = z.string().nullable()
const resultado = z.enum(['aprovado', 'aprovado_recuperacao', 'reprovado', 'reprovado_frequencia']).nullable()

export const turmasSchema = z.array(z.object({ id: z.number().int(), nome: z.string(), ano: z.number().int() }))
export const alunosSchema = z.array(z.object({ id: z.number().int(), nome: z.string(), email: z.string() }))

const alunoSchema = z.object({ id: z.number().int(), nome: z.string(), data_nascimento: z.string().nullable() })
const matriculaSchema = z.object({
  turma: z.string(),
  inicio: z.string().nullable(),
  fim: z.string().nullable(),
  transferido_de: z.string().nullable(),
  transferido_para: z.string().nullable(),
})

export const fichaSchema = z.object({
  escola: z.string(),
  aluno: alunoSchema,
  ano: z.number().int(),
  matriculas: z.array(matriculaSchema),
  saida: z.string().nullable(),
  bimestres: z.array(z.number().int()),
  disciplinas: z.array(z.object({
    disciplina: z.string(),
    notas: z.array(z.object({ bimestre: z.number().int(), nota: decimal })),
    media_anual: decimal,
    recuperacao: decimal,
    nota_final: decimal,
    aulas: z.number().int().nullable(),
    faltas: z.number().int().nullable(),
    resultado,
  })),
  frequencia: decimal,
  resultado_final: resultado,
  faltantes: z.array(z.string()),
})

export const ataSchema = z.object({
  escola: z.string(),
  turma: z.string(),
  ano: z.number().int(),
  disciplinas: z.array(z.object({ id: z.number().int(), nome: z.string() })),
  alunos: z.array(z.object({
    id: z.number().int(),
    nome: z.string(),
    matricula: matriculaSchema,
    resultados: z.array(z.object({ disciplina_id: z.number().int(), nota_final: decimal, resultado })),
    resultado_final: resultado,
  })),
  faltantes: z.array(z.string()),
})

export const historicoSchema = z.object({
  escola: z.string(),
  aluno: alunoSchema,
  anos: z.array(z.object({
    ano: z.number().int(),
    matriculas: z.array(matriculaSchema),
    saida: z.string().nullable(),
    frequencia: decimal,
    disciplinas: z.array(z.object({ disciplina: z.string(), nota_final: decimal, resultado })),
    resultado_final: resultado,
  })),
  observacao: z.string(),
  faltantes: z.array(z.string()),
})

export type Turma = z.infer<typeof turmasSchema>[number]
export type Matricula = z.infer<typeof matriculaSchema>
export type Resultado = z.infer<typeof resultado>
export type Ficha = z.infer<typeof fichaSchema>
export type Ata = z.infer<typeof ataSchema>
export type Historico = z.infer<typeof historicoSchema>
