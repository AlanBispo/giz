import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link } from 'react-router'
import { z } from 'zod'

import { ErroHttp, mensagemDeErro } from '../../../lib/http'
import { atualizarMaterial, consultaDestinos, consultaMateriais, publicarMaterial } from '../api/materiais'
import { urlMaterialSchema, type Destino, type Material } from '../types'

import './materiais.css'

export function Materiais({ usuario, professor, inicio }: {
  usuario: number
  professor: boolean
  inicio: string
}) {
  const materiais = useQuery(consultaMateriais(usuario))
  const destinos = useQuery(consultaDestinos(usuario, professor))
  const [formulario, abrir] = useState<Material | 'novo' | null>(null)
  const [confirmacao, confirmar] = useState('')

  function abrirFormulario(material: Material | 'novo') {
    confirmar('')
    abrir(material)
  }

  return (
    <div className="area-materiais">
      <Link to={inicio}>Voltar ao início</Link>
      <h1>Materiais de apoio</h1>
      {professor && destinos.isPending && <p role="status">Carregando turmas e disciplinas…</p>}
      {professor && destinos.isError && (
        <>
          <p role="alert">Não foi possível atualizar as turmas e disciplinas.</p>
          <button type="button" onClick={() => void destinos.refetch()}>Tentar novamente</button>
        </>
      )}
      {professor && destinos.data?.length === 0 && <p>Nenhuma turma e disciplina atribuída a você.</p>}
      {professor && Boolean(destinos.data?.length) && !formulario && (
        <button type="button" onClick={() => abrirFormulario('novo')}>Novo material</button>
      )}
      {formulario && (
        <FormularioMaterial
          key={formulario === 'novo' ? 'novo' : formulario.id}
          usuario={usuario}
          destinos={destinos.data ?? []}
          material={formulario === 'novo' ? undefined : formulario}
          fechar={() => abrir(null)}
          concluir={(mensagem) => {
            abrir(null)
            confirmar(mensagem)
          }}
        />
      )}
      {confirmacao && <p role="status">{confirmacao}</p>}
      {materiais.isPending && <p role="status">Carregando materiais…</p>}
      {materiais.isError && (
        <>
          <p role="alert">Não foi possível atualizar os materiais.</p>
          <button type="button" onClick={() => void materiais.refetch()}>Tentar novamente</button>
        </>
      )}
      {materiais.data?.length === 0 && <p>Nenhum material publicado.</p>}
      {Boolean(materiais.data?.length) && (
        <ul className="lista-materiais">
          {materiais.data?.map((item) => {
            const link = urlMaterialSchema.safeParse(item.url)
            return (
              <li key={item.id}>
                <h2>{item.titulo}</h2>
                <p>{item.nome_turma} · {item.nome_disciplina}</p>
                {item.descricao && <p className="descricao-material">{item.descricao}</p>}
                {link.success ? (
                  <a href={link.data} target="_blank" rel="noopener noreferrer" aria-label={`Abrir ${item.titulo} em nova aba`}>
                    Abrir link
                  </a>
                ) : <p>Link indisponível.</p>}
                {professor && !formulario && (
                  <button type="button" onClick={() => abrirFormulario(item)} aria-label={`Editar ${item.titulo}`}>
                    Editar
                  </button>
                )}
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}

const dadosSchema = z.object({
  titulo: z.string().trim().min(1, 'Informe o título.').max(150),
  descricao: z.string().trim().max(2000),
  url: urlMaterialSchema,
})

function FormularioMaterial({ usuario, destinos, material, fechar, concluir }: {
  usuario: number
  destinos: Destino[]
  material?: Material
  fechar: () => void
  concluir: (mensagem: string) => void
}) {
  const schema = dadosSchema.extend({
    destino: material ? z.string() : z.string().regex(/^\d+:\d+$/, 'Selecione uma turma e disciplina.'),
  })
  type Campos = z.infer<typeof schema>
  const cliente = useQueryClient()
  const { register, handleSubmit, formState: { errors } } = useForm<Campos>({
    resolver: zodResolver(schema),
    defaultValues: {
      destino: '',
      titulo: material?.titulo ?? '',
      descricao: material?.descricao ?? '',
      url: material?.url ?? '',
    },
  })
  const queryKey = consultaMateriais(usuario).queryKey
  const gravar = useMutation({
    mutationFn: ({ destino, ...dados }: Campos) => {
      if (material) return atualizarMaterial(dados, material)
      const [turma, disciplina] = destino.split(':').map(Number)
      return publicarMaterial(dados, turma, disciplina)
    },
    onSuccess: async () => {
      await cliente.invalidateQueries({ queryKey, exact: true })
      concluir(material ? 'Material atualizado.' : 'Material publicado.')
    },
    networkMode: 'always',
    gcTime: 0,
  })
  const status = gravar.error instanceof ErroHttp ? gravar.error.status : null
  const mudou = status === 409 || status === 404

  return (
    <form className="formulario-material" noValidate onSubmit={handleSubmit((campos) => gravar.mutate(campos))}>
      <h2>{material ? 'Editar material' : 'Publicar material'}</h2>
      {material ? <p>{material.nome_turma} · {material.nome_disciplina}</p> : (
        <label>
          Turma e disciplina
          <select {...register('destino')} aria-invalid={Boolean(errors.destino)} disabled={gravar.isPending}>
            <option value="">Selecione</option>
            {destinos.map(({ turma, disciplina, nome_turma, nome_disciplina }) => (
              <option key={`${turma}:${disciplina}`} value={`${turma}:${disciplina}`}>
                {nome_turma} · {nome_disciplina}
              </option>
            ))}
          </select>
          {errors.destino && <span role="alert">{errors.destino.message}</span>}
        </label>
      )}
      <label>
        Título
        <input {...register('titulo')} maxLength={150} aria-invalid={Boolean(errors.titulo)} disabled={gravar.isPending} />
        {errors.titulo && <span role="alert">{errors.titulo.message}</span>}
      </label>
      <label>
        Link
        <input type="url" {...register('url')} maxLength={2048} aria-invalid={Boolean(errors.url)} disabled={gravar.isPending} />
        {errors.url && <span role="alert">{errors.url.message}</span>}
      </label>
      <label>
        Descrição (opcional)
        <textarea {...register('descricao')} maxLength={2000} rows={3} disabled={gravar.isPending} />
        {errors.descricao && <span role="alert">{errors.descricao.message}</span>}
      </label>
      {gravar.isError && <p role="alert">{status === 404
        ? 'Este material não está mais disponível para edição.'
        : mensagemDeErro(gravar.error, { titulo: 'Título', descricao: 'Descrição', url: 'Link' })}</p>}
      <div className="acoes-materiais">
        <button type="submit" disabled={gravar.isPending || mudou}>{gravar.isPending ? 'Salvando…' : 'Salvar material'}</button>
        <button type="button" disabled={gravar.isPending} onClick={() => {
          if (mudou) void cliente.invalidateQueries({ queryKey, exact: true })
          fechar()
        }}>{mudou ? 'Fechar e atualizar lista' : 'Cancelar'}</button>
      </div>
    </form>
  )
}
