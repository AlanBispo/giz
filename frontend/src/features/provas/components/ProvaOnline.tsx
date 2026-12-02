import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useFieldArray, useForm, useWatch } from 'react-hook-form'
import { Link, useParams } from 'react-router'
import { z } from 'zod'

import { ErroHttp, mensagemDeErro } from '../../../lib/http'
import {
  consultaMinhaProva, consultaProvaDoProfessor, corrigirEnvio, enviarProva, salvarProva,
} from '../api/provas'
import type { EnvioRecebido, ProvaDoAluno, ProvaDoProfessor, Questao } from '../types'

import './provas.css'

const formatoDataHora = new Intl.DateTimeFormat('pt-BR', {
  dateStyle: 'short', timeStyle: 'short', timeZone: 'America/Sao_Paulo',
})
const dataHora = (valor: string) => formatoDataHora.format(new Date(valor))
const decimal = (valor: string) => valor.replace('.', ',')
const numero = /^\d{1,3}([.,]\d{1,2})?$/
const paraApi = (valor: string) => valor.trim().replace(',', '.')

export default function ProvaOnline({ usuario, professor }: { usuario: number; professor: boolean }) {
  const { publicacaoId = '' } = useParams()
  return (
    <div className="area-provas">
      <Link to="/atividades">Voltar às atividades e provas</Link>
      {professor
        ? <ProvaDoProfessorView usuario={usuario} publicacao={publicacaoId} />
        : <ProvaDoAlunoView usuario={usuario} publicacao={publicacaoId} />}
    </div>
  )
}

function Cabecalho({ publicacao }: { publicacao: ProvaDoProfessor['publicacao'] }) {
  return (
    <>
      <h1>{publicacao.titulo}</h1>
      <p>
        {publicacao.nome_turma} · {publicacao.nome_disciplina} · {publicacao.numero_bimestre}º bimestre ·
        {' '}{decimal(publicacao.valor)} pontos
      </p>
    </>
  )
}

function Falha({ erro, tentar }: { erro: unknown; tentar: () => void }) {
  if (erro instanceof ErroHttp && erro.status === 404) return <p role="alert">Prova on-line não encontrada.</p>
  return <>
    <p role="alert">Não foi possível carregar a prova.</p>
    <button type="button" onClick={tentar}>Tentar novamente</button>
  </>
}

function ProvaDoProfessorView({ usuario, publicacao }: { usuario: number; publicacao: string }) {
  const consulta = useQuery(consultaProvaDoProfessor(usuario, publicacao))
  if (consulta.isPending) return <p role="status">Carregando prova…</p>
  if (consulta.isError) return <Falha erro={consulta.error} tentar={() => void consulta.refetch()} />
  const dados = consulta.data
  return (
    <>
      <Cabecalho publicacao={dados.publicacao} />
      <button type="button" disabled={consulta.isFetching} onClick={() => void consulta.refetch()}>
        {consulta.isFetching ? 'Atualizando…' : 'Atualizar prova e respostas'}
      </button>
      {dados.prova && dados.envios.length > 0
        ? <ProvaFechada prova={dados.prova} />
        : <PreparoProva usuario={usuario} dados={dados} />}
      <h2>Respostas recebidas</h2>
      {dados.envios.length === 0 && <p>Nenhum aluno enviou a prova ainda.</p>}
      {dados.prova && dados.envios.map((envio) => (
        <CorrecaoEnvio key={`${envio.id}:${envio.nota}`} usuario={usuario}
          publicacao={dados.publicacao} questoes={dados.prova?.questoes ?? []} envio={envio} />
      ))}
    </>
  )
}

function ProvaFechada({ prova }: { prova: NonNullable<ProvaDoProfessor['prova']> }) {
  return (
    <section aria-label="Prova aplicada">
      <p>Disponível de {dataHora(prova.abre_em)} a {dataHora(prova.fecha_em)}, no horário de São Paulo.</p>
      <p>A prova já recebeu respostas e não pode mais ser alterada.</p>
      <ol className="questoes-prova">
        {prova.questoes.map((questao) => (
          <li key={questao.id}><p className="texto-prova">{questao.enunciado}</p><small>{decimal(questao.valor)} pontos</small></li>
        ))}
      </ol>
    </section>
  )
}

const preparoSchema = z.object({
  abre_em: z.string().min(1, 'Informe a abertura.'),
  fecha_em: z.string().min(1, 'Informe o encerramento.'),
  questoes: z.array(z.object({
    enunciado: z.string().trim().min(1, 'Escreva o enunciado.').max(5000),
    valor: z.string().trim().regex(numero, 'Informe um valor com até duas casas decimais.')
      .refine((valor) => Number(paraApi(valor)) > 0, 'O valor deve ser maior que zero.'),
  })).min(1, 'Inclua ao menos uma questão.').max(50),
}).refine(({ abre_em, fecha_em }) => !abre_em || !fecha_em || fecha_em > abre_em, {
  path: ['fecha_em'], message: 'O encerramento deve ser posterior à abertura.',
})
type Preparo = z.infer<typeof preparoSchema>

function PreparoProva({ usuario, dados }: { usuario: number; dados: ProvaDoProfessor }) {
  const cliente = useQueryClient()
  const publicacao = String(dados.publicacao.id)
  const { register, control, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<Preparo>({
    resolver: zodResolver(preparoSchema),
    defaultValues: dados.prova
      ? {
          abre_em: dados.prova.abre_em.slice(0, 16),
          fecha_em: dados.prova.fecha_em.slice(0, 16),
          questoes: dados.prova.questoes.map(({ enunciado, valor }) => ({ enunciado, valor: decimal(valor) })),
        }
      : { abre_em: '', fecha_em: '', questoes: [{ enunciado: '', valor: '' }] },
  })
  const { fields, append, remove } = useFieldArray({ control, name: 'questoes' })
  const salvar = useMutation({
    mutationFn: (entrada: Preparo) => salvarProva(publicacao, {
      ...entrada, questoes: entrada.questoes.map(({ enunciado, valor }) => ({ enunciado, valor: paraApi(valor) })),
    }),
    onSuccess: (resposta) => cliente.setQueryData(consultaProvaDoProfessor(usuario, publicacao).queryKey, resposta),
    onError: async (erro) => {
      if (erro instanceof ErroHttp && erro.status === 400) {
        await cliente.invalidateQueries({ queryKey: consultaProvaDoProfessor(usuario, publicacao).queryKey })
      }
    },
    networkMode: 'always',
  })
  const soma = useWatch({ control, name: 'questoes' }).reduce((total, { valor }) => total + (numero.test(valor.trim()) ? Number(paraApi(valor)) : 0), 0)

  return (
    <form noValidate onSubmit={handleSubmit(async (entrada) => {
      try {
        await salvar.mutateAsync(entrada)
      } catch (erro) {
        setError('root', { message: mensagemDeErro(erro, { abre_em: 'Abertura', fecha_em: 'Encerramento', questoes: 'Questões' }) })
      }
    })}>
      <fieldset disabled={isSubmitting}>
        <legend>{dados.prova ? 'Editar prova on-line' : 'Preparar prova on-line'}</legend>
        <p>As questões são dissertativas e a soma dos valores deve ser igual ao valor da prova. Depois da
          abertura, só o encerramento pode mudar; depois do primeiro envio, nada muda.</p>
        <div className="janela-prova">
          <label>Abertura (horário de São Paulo)
            <input type="datetime-local" {...register('abre_em')} />
          </label>
          <label>Encerramento (horário de São Paulo)
            <input type="datetime-local" {...register('fecha_em')} />
          </label>
        </div>
        {errors.abre_em && <p role="alert">{errors.abre_em.message}</p>}
        {errors.fecha_em && <p role="alert">{errors.fecha_em.message}</p>}
        <ol className="questoes-prova">
          {fields.map((campo, indice) => (
            <li key={campo.id}>
              <label>Enunciado da questão {indice + 1}
                <textarea rows={3} maxLength={5000} {...register(`questoes.${indice}.enunciado`)} />
              </label>
              <label>Valor
                <input inputMode="decimal" {...register(`questoes.${indice}.valor`)} />
              </label>
              {errors.questoes?.[indice]?.enunciado && <p role="alert">{errors.questoes[indice].enunciado.message}</p>}
              {errors.questoes?.[indice]?.valor && <p role="alert">{errors.questoes[indice].valor.message}</p>}
              {fields.length > 1 && <button type="button" onClick={() => remove(indice)}>Remover questão</button>}
            </li>
          ))}
        </ol>
        {errors.questoes?.root && <p role="alert">{errors.questoes.root.message}</p>}
        <button type="button" disabled={fields.length >= 50} onClick={() => append({ enunciado: '', valor: '' })}>
          Adicionar questão
        </button>
        <p role="status">Soma das questões: {decimal(soma.toFixed(2))} de {decimal(dados.publicacao.valor)} pontos.</p>
        {errors.root && <p role="alert">{errors.root.message}</p>}
        {salvar.isSuccess && <p role="status">Prova salva.</p>}
        <button type="submit">{isSubmitting ? 'Salvando…' : 'Salvar prova'}</button>
      </fieldset>
    </form>
  )
}

function CorrecaoEnvio({ usuario, publicacao, questoes, envio }: {
  usuario: number
  publicacao: ProvaDoProfessor['publicacao']
  questoes: Questao[]
  envio: EnvioRecebido
}) {
  const cliente = useQueryClient()
  const id = String(publicacao.id)
  const consulta = consultaProvaDoProfessor(usuario, id)
  const porQuestao = new Map(questoes.map((questao) => [questao.id, questao]))
  const schema = z.object({
    pontos: z.array(z.object({
      questao: z.number().int(),
      pontos: z.string().trim().regex(numero, 'Informe os pontos com até duas casas decimais.'),
    })).superRefine((itens, ctx) => itens.forEach(({ questao, pontos }, indice) => {
      const maximo = porQuestao.get(questao)?.valor ?? '0'
      if (numero.test(pontos) && Number(paraApi(pontos)) > Number(maximo)) {
        ctx.addIssue({ code: 'custom', path: [indice, 'pontos'], message: `Informe de 0 a ${decimal(maximo)}.` })
      }
    })),
  })
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
    defaultValues: {
      pontos: envio.respostas.map(({ questao, pontos }) => ({ questao, pontos: pontos === null ? '' : decimal(pontos) })),
    },
  })
  const corrigir = useMutation({
    mutationFn: (pontos: { questao: number; pontos: string }[]) => corrigirEnvio(id, envio.id, publicacao.versao, pontos),
    onSuccess: (resposta) => cliente.setQueryData(consulta.queryKey, resposta),
    onError: async (erro) => {
      if (erro instanceof ErroHttp && erro.status === 409) await cliente.invalidateQueries({ queryKey: consulta.queryKey })
    },
    networkMode: 'always',
  })

  return (
    <form noValidate className="envio-prova" onSubmit={handleSubmit(async ({ pontos }) => {
      try {
        await corrigir.mutateAsync(pontos.map((item) => ({ ...item, pontos: paraApi(item.pontos) })))
      } catch (erro) {
        setError('root', { message: mensagemDeErro(erro) })
      }
    })}>
      <fieldset disabled={isSubmitting}>
        <legend>{envio.aluno}</legend>
        <p>Enviada em {dataHora(envio.enviada_em)} · {envio.nota === null ? 'Sem nota' : `Nota: ${decimal(envio.nota)}`}</p>
        <ol className="questoes-prova">
          {envio.respostas.map((resposta, indice) => {
            const questao = porQuestao.get(resposta.questao)
            return (
              <li key={resposta.questao}>
                <p className="texto-prova">{questao?.enunciado}</p>
                <p className="texto-prova resposta-prova">{resposta.texto || 'Sem resposta.'}</p>
                <label>Pontos (0 a {decimal(questao?.valor ?? '0')})
                  <input inputMode="decimal" {...register(`pontos.${indice}.pontos`)} />
                </label>
                {errors.pontos?.[indice]?.pontos && <p role="alert">{errors.pontos[indice].pontos.message}</p>}
              </li>
            )
          })}
        </ol>
        {errors.root && <p role="alert">{errors.root.message}</p>}
        <button type="submit">{isSubmitting ? 'Salvando…' : 'Salvar correção'}</button>
      </fieldset>
    </form>
  )
}

function ProvaDoAlunoView({ usuario, publicacao }: { usuario: number; publicacao: string }) {
  const consulta = useQuery(consultaMinhaProva(usuario, publicacao))
  if (consulta.isPending) return <p role="status">Carregando prova…</p>
  if (consulta.isError) return <Falha erro={consulta.error} tentar={() => void consulta.refetch()} />
  const dados = consulta.data
  const pontos = new Map(dados.envio?.respostas.map((resposta) => [resposta.questao, resposta]) ?? [])
  return (
    <>
      <Cabecalho publicacao={dados.publicacao} />
      <p>Disponível de {dataHora(dados.abre_em)} a {dataHora(dados.fecha_em)}, no horário de São Paulo.</p>
      {dados.nota !== null && <p role="status">Nota: {decimal(dados.nota)}</p>}
      {dados.envio && (
        <>
          <p role="status">Prova enviada em {dataHora(dados.envio.enviada_em)}
            {dados.nota === null && ', aguardando correção'}.</p>
          <ol className="questoes-prova">
            {dados.questoes.map((questao) => {
              const resposta = pontos.get(questao.id)
              return (
                <li key={questao.id}>
                  <p className="texto-prova">{questao.enunciado}</p>
                  <p className="texto-prova resposta-prova">{resposta?.texto || 'Sem resposta.'}</p>
                  <small>{resposta?.pontos == null ? `Vale ${decimal(questao.valor)} pontos`
                    : `${decimal(resposta.pontos)} de ${decimal(questao.valor)} pontos`}</small>
                </li>
              )
            })}
          </ol>
        </>
      )}
      {dados.pode_enviar && <ResponderProva key={dados.questoes.map(({ id }) => id).join()} usuario={usuario} dados={dados} />}
      {!dados.pode_enviar && !dados.envio && dados.nota === null && <>
        <p>{new Date(dados.abre_em) > new Date() ? 'A prova ainda não está aberta.' : 'O envio não está disponível.'}</p>
        <button type="button" disabled={consulta.isFetching} onClick={() => void consulta.refetch()}>
          {consulta.isFetching ? 'Atualizando…' : 'Atualizar'}
        </button>
      </>}
    </>
  )
}

const respostasSchema = z.object({
  respostas: z.array(z.object({ questao: z.number().int(), texto: z.string().max(5000) })),
  confirmacao: z.boolean().refine(Boolean, 'Confirme que deseja enviar a prova.'),
})

function ResponderProva({ usuario, dados }: { usuario: number; dados: ProvaDoAluno }) {
  const cliente = useQueryClient()
  const publicacao = String(dados.publicacao.id)
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<z.infer<typeof respostasSchema>>({
    resolver: zodResolver(respostasSchema),
    defaultValues: { respostas: dados.questoes.map(({ id }) => ({ questao: id, texto: '' })), confirmacao: false },
  })
  const enviar = useMutation({
    mutationFn: (respostas: { questao: number; texto: string }[]) => enviarProva(publicacao, respostas),
    onSuccess: () => cliente.invalidateQueries({ queryKey: consultaMinhaProva(usuario, publicacao).queryKey }),
    networkMode: 'always',
  })

  return (
    <form noValidate onSubmit={handleSubmit(async ({ respostas }) => {
      try {
        await enviar.mutateAsync(respostas)
      } catch (erro) {
        setError('root', {
          message: erro instanceof ErroHttp && erro.status === 404
            ? 'Você não tem mais acesso a esta prova.'
            : mensagemDeErro(erro),
        })
      }
    })}>
      <fieldset disabled={isSubmitting}>
        <legend>Suas respostas</legend>
        <p>As respostas ficam só nesta página até o envio. Se a página for fechada antes, elas se perdem.</p>
        <ol className="questoes-prova">
          {dados.questoes.map((questao, indice) => (
            <li key={questao.id}>
              <label>
                <span className="texto-prova">{questao.enunciado}</span>
                <small>{decimal(questao.valor)} pontos</small>
                <textarea rows={5} maxLength={5000} {...register(`respostas.${indice}.texto`)} />
              </label>
            </li>
          ))}
        </ol>
        <label className="confirmacao-prova">
          <input type="checkbox" {...register('confirmacao')} />
          Revisei minhas respostas. Sei que o envio é único e não poderá ser alterado.
        </label>
        {errors.confirmacao && <p role="alert">{errors.confirmacao.message}</p>}
        {errors.root && <p role="alert">{errors.root.message}</p>}
        <button type="submit">{isSubmitting ? 'Enviando…' : 'Enviar prova'}</button>
      </fieldset>
    </form>
  )
}
