import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useForm, useWatch } from 'react-hook-form'
import { Link } from 'react-router'
import { z } from 'zod'

import { ErroHttp, mensagemDeErro } from '../../../lib/http'
import { senhaSchema } from '../../../lib/validacao'
import {
  area, atualizarVinculo, cadastrarResponsavel, consultaGestao, habilitarVinculo, nomeArea, type Aluno, type Vinculo,
} from '../api/responsaveis'

const referencia = z.string().trim().min(1, 'Informe a referência.').max(150)
const contaSchema = z.object({
  nome: z.string().trim().min(1, 'Informe o nome.').max(150),
  email: z.email('Informe um e-mail válido.').max(254),
  senha: senhaSchema.refine((valor) => valor.trim().length >= 8, 'Use pelo menos oito caracteres.'),
})
const vinculoSchema = z.object({
  aluno: z.string().min(1, 'Selecione um aluno.'),
  responsavel: z.string().min(1, 'Selecione um responsável.'),
  comprovacao: z.enum(['filiacao', 'representacao']),
  nascimento_conferido: z.iso.date('Confira a data de nascimento.'),
  referencia_identidade: referencia,
  referencia_comprovacao: referencia,
})
const acaoSchema = z.object({
  acao: z.enum(['restricao', 'continuar', 'encerrar']),
  bloqueios: z.array(area),
  referencia_restricao: z.string().trim().max(150),
  fundamento_continuidade: z.string().trim().max(500),
}).superRefine((dados, contexto) => {
  if (dados.acao === 'restricao' && !dados.referencia_restricao) {
    contexto.addIssue({ code: 'custom', path: ['referencia_restricao'], message: 'Informe a referência da decisão.' })
  }
  if (dados.acao === 'continuar' && !dados.fundamento_continuidade) {
    contexto.addIssue({ code: 'custom', path: ['fundamento_continuidade'], message: 'Registre o fundamento.' })
  }
})

function Erros({ erros }: { erros: Record<string, { message?: string } | undefined> }) {
  const mensagens = Object.values(erros).flatMap((erro) => erro?.message ? [erro.message] : [])
  return mensagens.length ? <p role="alert">{mensagens.join(' ')}</p> : null
}

export default function GestaoResponsaveis({ usuario, inicio }: { usuario: number; inicio: string }) {
  const opcoes = consultaGestao(usuario)
  const consulta = useQuery(opcoes)
  const cliente = useQueryClient()
  const [edicao, editar] = useState<number | null>(null)
  const atualizar = () => cliente.invalidateQueries({ queryKey: opcoes.queryKey })
  return (
    <>
      <Link to={inicio}>Voltar ao início</Link>
      <h1>Vínculos de responsáveis</h1>
      {consulta.isPending && <p role="status">Carregando vínculos…</p>}
      {consulta.isError && <p role="alert">Não foi possível carregar os vínculos.</p>}
      {consulta.data && (
        <>
          <NovaConta atualizar={atualizar} />
          <NovoVinculo alunos={consulta.data.alunos} responsaveis={consulta.data.responsaveis} atualizar={atualizar} />
          <section>
            <h2>Vínculos registrados</h2>
            {consulta.data.vinculos.length === 0 && <p>Nenhum vínculo registrado.</p>}
            <ul>
              {consulta.data.vinculos.map((vinculo) => (
                <li key={vinculo.id}>
                  <p><strong>{vinculo.aluno.nome}</strong> · {vinculo.responsavel.nome} ({vinculo.responsavel.email})</p>
                  <p>Conferido em {new Date(vinculo.conferido_em).toLocaleDateString('pt-BR')} por {vinculo.nome_conferente}.
                    {' '}Identidade: {vinculo.referencia_identidade}. Representação ou filiação: {vinculo.referencia_comprovacao}.</p>
                  {vinculo.exige_revisao && <p>Acesso suspenso por maioridade. Revise o vínculo.</p>}
                  {vinculo.bloqueios.length > 0 && <p>Bloqueios: {vinculo.bloqueios.map((item) => nomeArea[item]).join(', ')}.</p>}
                  {vinculo.referencia_restricao && <p>Referência da decisão: {vinculo.referencia_restricao}.</p>}
                  {vinculo.fundamento_continuidade && <p>Fundamento da continuidade: {vinculo.fundamento_continuidade}.</p>}
                  {vinculo.encerrado_em ? <p>Vínculo encerrado.</p> : edicao === vinculo.id
                    ? <EditarVinculo vinculo={vinculo} atualizar={atualizar}
                      fechar={() => editar((atual) => atual === vinculo.id ? null : atual)} />
                    : <button type="button" onClick={() => editar(vinculo.id)}>Gerenciar vínculo</button>}
                </li>
              ))}
            </ul>
          </section>
        </>
      )}
    </>
  )
}

function NovaConta({ atualizar }: { atualizar: () => Promise<void> }) {
  const { register, handleSubmit, formState: { errors, isSubmitting }, reset, resetField } = useForm<z.infer<typeof contaSchema>>({
    resolver: zodResolver(contaSchema),
  })
  const gravar = useMutation({ mutationFn: cadastrarResponsavel, onSuccess: atualizar, networkMode: 'always', gcTime: 0 })
  return (
    <section>
      <h2>Cadastrar conta de responsável</h2>
      <form noValidate onSubmit={handleSubmit(async (dados) => {
        try { await gravar.mutateAsync(dados); reset() } catch { resetField('senha') }
      })}>
        <label>Nome <input {...register('nome')} disabled={isSubmitting} /></label>
        <label>E-mail <input type="email" {...register('email')} disabled={isSubmitting} /></label>
        <label>Senha inicial <input type="password" autoComplete="new-password" {...register('senha')} disabled={isSubmitting} /></label>
        <Erros erros={errors} />
        {gravar.isError && <p role="alert">{mensagemDeErro(gravar.error)}</p>}
        {gravar.isSuccess && <p role="status">Conta cadastrada.</p>}
        <button type="submit" disabled={isSubmitting}>Cadastrar conta</button>
      </form>
    </section>
  )
}

function NovoVinculo({ alunos, responsaveis, atualizar }: {
  alunos: Aluno[]
  responsaveis: Pick<Aluno, 'id' | 'nome' | 'email'>[]
  atualizar: () => Promise<void>
}) {
  const { register, handleSubmit, setValue, reset, formState: { errors, isSubmitting } } = useForm<z.infer<typeof vinculoSchema>>({
    resolver: zodResolver(vinculoSchema), defaultValues: { comprovacao: 'filiacao' },
  })
  const gravar = useMutation({ mutationFn: habilitarVinculo, onSuccess: atualizar, networkMode: 'always', gcTime: 0 })
  return (
    <section>
      <h2>Habilitar vínculo</h2>
      <p>Confira no prontuário a data de nascimento e registre as referências da identidade e da filiação ou representação legal.</p>
      <form noValidate onSubmit={handleSubmit(async (dados) => {
        try { await gravar.mutateAsync(dados); reset() } catch { return }
      })}>
        <label>Aluno
          <select {...register('aluno', { onChange: (evento) => {
            const aluno = alunos.find(({ id }) => String(id) === evento.target.value)
            setValue('nascimento_conferido', aluno?.data_nascimento ?? '')
          } })}>
            <option value="">Selecione</option>
            {alunos.map((aluno) => <option key={aluno.id} value={aluno.id}>{aluno.nome} ({aluno.email || aluno.id})</option>)}
          </select>
        </label>
        <label>Responsável
          <select {...register('responsavel')}>
            <option value="">Selecione</option>
            {responsaveis.map((pessoa) => <option key={pessoa.id} value={pessoa.id}>{pessoa.nome} ({pessoa.email})</option>)}
          </select>
        </label>
        <label>Data de nascimento conferida <input type="date" {...register('nascimento_conferido')} /></label>
        <label>Tipo de comprovação
          <select {...register('comprovacao')}>
            <option value="filiacao">Filiação</option>
            <option value="representacao">Representação legal</option>
          </select>
        </label>
        <label>Referência da identidade <input {...register('referencia_identidade')} /></label>
        <label>Referência da filiação ou representação <input {...register('referencia_comprovacao')} /></label>
        <Erros erros={errors} />
        {gravar.isError && <p role="alert">{mensagemDeErro(gravar.error)}</p>}
        {gravar.isSuccess && <p role="status">Vínculo registrado.</p>}
        <button type="submit" disabled={isSubmitting || !alunos.length || !responsaveis.length}>Registrar vínculo</button>
      </form>
    </section>
  )
}

function EditarVinculo({ vinculo, atualizar, fechar }: { vinculo: Vinculo; atualizar: () => Promise<void>; fechar: () => void }) {
  const { control, register, handleSubmit, formState: { errors, isSubmitting } } = useForm<z.infer<typeof acaoSchema>>({
    resolver: zodResolver(acaoSchema),
    defaultValues: { acao: 'restricao', bloqueios: vinculo.bloqueios, referencia_restricao: '', fundamento_continuidade: '' },
  })
  const acao = useWatch({ control, name: 'acao' })
  const [restricaoBase] = useState(vinculo.restricao_em)
  const gravar = useMutation({
    mutationFn: atualizarVinculo,
    onSuccess: atualizar,
    onError: (erro) => erro instanceof ErroHttp && erro.status === 409 ? atualizar() : undefined,
    networkMode: 'always', gcTime: 0,
  })
  return (
    <form noValidate onSubmit={handleSubmit((dados) => gravar.mutateAsync({
      id: vinculo.id,
      dados: acao === 'restricao' ? { acao, bloqueios: dados.bloqueios, referencia_restricao: dados.referencia_restricao, restricao_base: restricaoBase }
        : acao === 'continuar' ? { acao, fundamento_continuidade: dados.fundamento_continuidade } : { acao },
    }).then(fechar).catch(() => undefined))}>
      <label>Ação
        <select {...register('acao')} disabled={isSubmitting}>
          <option value="restricao">Registrar ou revisar restrição judicial</option>
          <option value="continuar">Registrar continuidade após maioridade</option>
          <option value="encerrar">Encerrar acesso deste responsável</option>
        </select>
      </label>
      {acao === 'restricao' && <fieldset disabled={isSubmitting}>
        <legend>Áreas bloqueadas pela decisão</legend>
        <p>O bloqueio de notas também oculta o boletim, que contém resultados de avaliações.</p>
        {area.options.map((valor) => <label key={valor}>
          <input type="checkbox" value={valor} {...register('bloqueios')} /> {nomeArea[valor]}
        </label>)}
        <label>Referência da decisão <input {...register('referencia_restricao')} /></label>
      </fieldset>}
      {acao === 'continuar' && <label>Fundamento da continuidade
        <textarea {...register('fundamento_continuidade')} disabled={isSubmitting} />
      </label>}
      {acao === 'encerrar' && <p>Confirme o encerramento para {vinculo.responsavel.nome} e {vinculo.aluno.nome}.</p>}
      <Erros erros={errors} />
      {gravar.isError && <p role="alert">{mensagemDeErro(gravar.error)}</p>}
      <button type="submit" disabled={isSubmitting}>Confirmar ação</button>
      <button type="button" disabled={isSubmitting} onClick={fechar}>Voltar</button>
    </form>
  )
}
