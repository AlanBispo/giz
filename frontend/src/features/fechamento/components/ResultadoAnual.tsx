import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link } from 'react-router'
import { z } from 'zod'

import { TabelaResultadoAnual } from '../../../components/TabelaResultadoAnual'
import { mensagemDeErro } from '../../../lib/http'
import type { Apuracao } from '../../../lib/resultadoAnual'
import {
  consultaApuracaoDaTurma, consultaMeuResultado, consultaRecuperacao, consultaTurmas, consultaVinculos,
  fecharTurma, registrarRecuperacao,
} from '../api/resultadoAnual'

import './resultado-anual.css'

type Modo = 'aluno' | 'professor' | 'gestao'

export default function ResultadoAnual({ usuario, modo, diretoria, inicio }: {
  usuario: number
  modo: Modo
  diretoria: boolean
  inicio: string
}) {
  return (
    <div className="area-resultado-anual">
      <Link to={inicio}>Voltar ao início</Link>
      <h1>{modo === 'professor' ? 'Recuperação' : 'Resultado anual'}</h1>
      <p>
        Média simples dos bimestres, com uma casa decimal. Abaixo da média mínima, a recuperação vale
        (média + recuperação) ÷ 2, sem reduzir a média. Frequência abaixo de 75% reprova.
      </p>
      {modo === 'aluno' && <MeuResultado usuario={usuario} />}
      {modo === 'professor' && <SeletorDeVinculo usuario={usuario} />}
      {modo === 'gestao' && <SeletorDeTurma usuario={usuario} diretoria={diretoria} />}
    </div>
  )
}

function Falha({ mensagem, tentar }: { mensagem: string; tentar: () => void }) {
  return <>
    <p role="alert">{mensagem}</p>
    <button type="button" onClick={tentar}>Tentar novamente</button>
  </>
}

function MeuResultado({ usuario }: { usuario: number }) {
  const consulta = useQuery(consultaMeuResultado(usuario))
  if (consulta.isPending) return <p role="status">Carregando resultado…</p>
  if (consulta.isError) return <Falha mensagem="Não foi possível carregar o resultado." tentar={() => void consulta.refetch()} />
  return <TabelaResultadoAnual itens={consulta.data} />
}

function SeletorDeTurma({ usuario, diretoria }: { usuario: number; diretoria: boolean }) {
  const [turma, selecionar] = useState('')
  const turmas = useQuery(consultaTurmas(usuario))
  if (turmas.isPending) return <p role="status">Carregando turmas…</p>
  if (turmas.isError) return <Falha mensagem="Não foi possível carregar as turmas." tentar={() => void turmas.refetch()} />
  if (!turmas.data.length) return <p>Nenhuma turma cadastrada.</p>
  return (
    <>
      <label>Turma
        <select value={turma} onChange={(evento) => selecionar(evento.target.value)}>
          <option value="">Selecione</option>
          {turmas.data.map(({ id, nome, ano }) => <option key={id} value={id}>{nome} ({ano})</option>)}
        </select>
      </label>
      {turma && <ApuracaoDaTurma key={turma} usuario={usuario} turma={turma} diretoria={diretoria} />}
    </>
  )
}

function ApuracaoDaTurma({ usuario, turma, diretoria }: { usuario: number; turma: string; diretoria: boolean }) {
  const queryClient = useQueryClient()
  const opcoes = consultaApuracaoDaTurma(usuario, turma)
  const consulta = useQuery(opcoes)
  const fechar = useMutation({
    mutationFn: () => fecharTurma(turma),
    onSuccess: (itens) => queryClient.setQueryData(opcoes.queryKey, itens),
  })
  if (consulta.isPending) return <p role="status">Carregando apuração…</p>
  if (consulta.isError) return <Falha mensagem="Não foi possível carregar a apuração." tentar={() => void consulta.refetch()} />

  const abertos = consulta.data.filter(({ fechado_em }) => !fechado_em)
  const pendentes = abertos.filter(({ resultado }) => resultado === 'pendente').length
  const recuperacoes = consulta.data.filter(({ recuperacao }) => recuperacao !== null).length
  return (
    <>
      <p>
        {abertos.length - pendentes} prontos para fechar · {pendentes} com pendência ·{' '}
        {consulta.data.length - abertos.length} fechados · {recuperacoes} com recuperação registrada
      </p>
      {diretoria && abertos.length - pendentes > 0 && (
        <button type="button" disabled={fechar.isPending} onClick={() => fechar.mutate()}>
          {fechar.isPending ? 'Fechando…' : 'Fechar resultados sem pendência'}
        </button>
      )}
      {fechar.isError && <p role="alert">{mensagemDeErro(fechar.error)}</p>}
      {fechar.isSuccess && <p role="status">Resultados fechados.</p>}
      <TabelaResultadoAnual itens={consulta.data} mostrarAluno />
    </>
  )
}

function SeletorDeVinculo({ usuario }: { usuario: number }) {
  const [vinculo, selecionar] = useState('')
  const vinculos = useQuery(consultaVinculos(usuario))
  if (vinculos.isPending) return <p role="status">Carregando turmas e disciplinas…</p>
  if (vinculos.isError) return <Falha mensagem="Não foi possível carregar suas turmas." tentar={() => void vinculos.refetch()} />
  if (!vinculos.data.length) return <p>Nenhuma turma e disciplina vinculada.</p>
  return (
    <>
      <label>Turma e disciplina
        <select value={vinculo} onChange={(evento) => selecionar(evento.target.value)}>
          <option value="">Selecione</option>
          {vinculos.data.map(({ id, nome_turma, nome_disciplina }) => (
            <option key={id} value={id}>{nome_turma} · {nome_disciplina}</option>
          ))}
        </select>
      </label>
      {vinculo && <Recuperacoes key={vinculo} usuario={usuario} vinculo={vinculo} />}
    </>
  )
}

function Recuperacoes({ usuario, vinculo }: { usuario: number; vinculo: string }) {
  const consulta = useQuery(consultaRecuperacao(usuario, vinculo))
  if (consulta.isPending) return <p role="status">Carregando alunos…</p>
  if (consulta.isError) return <Falha mensagem="Não foi possível carregar os alunos." tentar={() => void consulta.refetch()} />
  return (
    <TabelaResultadoAnual
      itens={consulta.data}
      mostrarAluno
      acao={(item) => item.recuperavel
        ? <FormularioRecuperacao usuario={usuario} vinculo={vinculo} item={item} />
        : '—'}
    />
  )
}

const recuperacaoSchema = z.object({
  nota: z.string().trim().regex(/^\d{1,3}([.,]\d{1,2})?$/, 'Informe uma nota como 6 ou 6,5.'),
})

function FormularioRecuperacao({ usuario, vinculo, item }: { usuario: number; vinculo: string; item: Apuracao }) {
  const queryClient = useQueryClient()
  const { register, handleSubmit, formState: { errors } } = useForm<z.infer<typeof recuperacaoSchema>>({
    resolver: zodResolver(recuperacaoSchema),
    defaultValues: { nota: item.recuperacao?.replace('.', ',') ?? '' },
  })
  const salvar = useMutation({
    mutationFn: (nota: string) => registrarRecuperacao(vinculo, item.aluno_id, nota.replace(',', '.')),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: consultaRecuperacao(usuario, vinculo).queryKey }),
  })
  const erro = errors.nota?.message ?? (salvar.isError ? mensagemDeErro(salvar.error) : undefined)
  return (
    <form className="formulario-recuperacao" noValidate onSubmit={handleSubmit(({ nota }) => salvar.mutate(nota))}>
      <input
        {...register('nota')}
        aria-label={`Recuperação de ${item.aluno}`}
        aria-invalid={erro ? true : undefined}
        inputMode="decimal"
        disabled={salvar.isPending}
      />
      <button type="submit" disabled={salvar.isPending}>Salvar</button>
      {erro && <span role="alert">{erro}</span>}
    </form>
  )
}
