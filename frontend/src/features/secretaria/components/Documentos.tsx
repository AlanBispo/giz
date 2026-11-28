import { zodResolver } from '@hookform/resolvers/zod'
import { useQuery } from '@tanstack/react-query'
import { type ReactNode, useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link } from 'react-router'
import { z } from 'zod'

import { consultaAlunos, consultaAta, consultaFicha, consultaHistorico, consultaTurmas } from '../api/documentos'
import type { Ata, Ficha, Historico, Matricula, Resultado } from '../types'

import './documentos.css'

type Tipo = 'ficha' | 'ata' | 'historico'
type Turma = { id: number; nome: string; ano: number }

const nomeDoDocumento: Record<Tipo, string> = {
  ficha: 'Ficha individual',
  ata: 'Ata de resultados finais',
  historico: 'Histórico escolar',
}
const nomeResultado: Record<NonNullable<Resultado>, string> = {
  aprovado: 'Aprovado',
  aprovado_recuperacao: 'Aprovado após recuperação',
  reprovado: 'Reprovado',
  reprovado_frequencia: 'Reprovado por frequência',
}
const data = (valor: string | null) => valor ? valor.split('-').reverse().join('/') : '—'
const decimal = (valor: string | null) => valor?.replace('.', ',') ?? '—'
const resultado = (valor: Resultado) => valor ? nomeResultado[valor] : 'Não fechado'

export default function Documentos({ usuario, inicio }: { usuario: number; inicio: string }) {
  const [tipo, escolher] = useState<Tipo | ''>('')
  return (
    <div className="area-documentos">
      <Link to={inicio}>Voltar ao início</Link>
      <h1>Documentos da secretaria</h1>
      <label>Documento
        <select value={tipo} onChange={(evento) => escolher(evento.target.value as Tipo | '')}>
          <option value="">Selecione</option>
          {Object.entries(nomeDoDocumento).map(([valor, nome]) => <option key={valor} value={valor}>{nome}</option>)}
        </select>
      </label>
      {tipo && <SeletorDeTurma key={tipo} usuario={usuario} tipo={tipo} />}
    </div>
  )
}

function Falha({ mensagem, tentar }: { mensagem: string; tentar: () => void }) {
  return <>
    <p role="alert">{mensagem}</p>
    <button type="button" onClick={tentar}>Tentar novamente</button>
  </>
}

function SeletorDeTurma({ usuario, tipo }: { usuario: number; tipo: Tipo }) {
  const [id, selecionar] = useState('')
  const turmas = useQuery(consultaTurmas(usuario))
  if (turmas.isPending) return <p role="status">Carregando turmas…</p>
  if (turmas.isError) return <Falha mensagem="Não foi possível carregar as turmas." tentar={() => void turmas.refetch()} />
  if (!turmas.data.length) return <p>Nenhuma turma cadastrada.</p>
  const turma = turmas.data.find((item) => String(item.id) === id)
  return (
    <>
      <label>{tipo === 'ata' ? 'Turma e ano' : 'Turma do aluno'}
        <select value={id} onChange={(evento) => selecionar(evento.target.value)}>
          <option value="">Selecione</option>
          {turmas.data.map(({ id, nome, ano }) => <option key={id} value={id}>{nome} ({ano})</option>)}
        </select>
      </label>
      {turma && (tipo === 'ata'
        ? <DocumentoAta key={turma.id} usuario={usuario} turma={String(turma.id)} />
        : <SeletorDeAluno key={turma.id} usuario={usuario} turma={turma} tipo={tipo} />)}
    </>
  )
}

function SeletorDeAluno({ usuario, turma, tipo }: { usuario: number; turma: Turma; tipo: Tipo }) {
  const [aluno, selecionar] = useState('')
  const alunos = useQuery(consultaAlunos(usuario, String(turma.id)))
  if (alunos.isPending) return <p role="status">Carregando alunos…</p>
  if (alunos.isError) return <Falha mensagem="Não foi possível carregar os alunos." tentar={() => void alunos.refetch()} />
  if (!alunos.data.length) return <p>Nenhum aluno matriculado na turma.</p>
  return (
    <>
      <label>Aluno
        <select value={aluno} onChange={(evento) => selecionar(evento.target.value)}>
          <option value="">Selecione</option>
          {alunos.data.map(({ id, nome, email }) => <option key={id} value={id}>{nome} ({email || `aluno ${id}`})</option>)}
        </select>
      </label>
      {aluno && (tipo === 'ficha'
        ? <DocumentoFicha key={aluno} usuario={usuario} aluno={aluno} ano={turma.ano} />
        : <PeriodoDoHistorico key={aluno} usuario={usuario} aluno={aluno} />)}
    </>
  )
}

const ano = z.string().trim().regex(/^(\d{4})?$/, 'Informe o ano com quatro dígitos.')
const periodoSchema = z.object({ de: ano, ate: ano }).refine(
  ({ de, ate }) => !de || !ate || Number(de) <= Number(ate),
  { message: 'O ano final deve ser igual ou posterior ao inicial.', path: ['ate'] },
)
type Periodo = z.infer<typeof periodoSchema>

function PeriodoDoHistorico({ usuario, aluno }: { usuario: number; aluno: string }) {
  const [periodo, definir] = useState<Periodo>({ de: '', ate: '' })
  const { register, handleSubmit, formState: { errors } } = useForm<Periodo>({
    resolver: zodResolver(periodoSchema), defaultValues: periodo,
  })
  return (
    <>
      <form className="periodo-historico" noValidate onSubmit={handleSubmit(definir)}>
        <label>Do ano (opcional)
          <input {...register('de')} inputMode="numeric" aria-invalid={errors.de ? true : undefined} />
        </label>
        <label>Até o ano (opcional)
          <input {...register('ate')} inputMode="numeric" aria-invalid={errors.ate ? true : undefined} />
        </label>
        <button type="submit">Aplicar período</button>
        {(errors.de ?? errors.ate) && <p role="alert">{(errors.de ?? errors.ate)?.message}</p>}
      </form>
      <DocumentoHistorico usuario={usuario} aluno={aluno} periodo={periodo} />
    </>
  )
}

function Emissao({ titulo, faltantes, children }: { titulo: string; faltantes: string[]; children: ReactNode }) {
  return (
    <section>
      {faltantes.length > 0 ? (
        <div className="faltantes" role="alert">
          <p><strong>Dados faltantes.</strong> Resolva antes de emitir o documento:</p>
          <ul>{faltantes.map((item) => <li key={item}>{item}</li>)}</ul>
        </div>
      ) : <p role="status">Documento completo, pronto para emissão.</p>}
      <button type="button" disabled={faltantes.length > 0} onClick={() => window.print()}>
        Imprimir {titulo.toLowerCase()}
      </button>
      <article className={faltantes.length ? 'documento-previa' : 'documento-impressao'} aria-label={titulo}>
        {children}
        <footer className="assinaturas">
          <p>Local e data: ____________________________________</p>
          <div>
            <p>Secretário(a) escolar</p>
            <p>Diretor(a)</p>
          </div>
        </footer>
      </article>
    </section>
  )
}

function Cabecalho({ titulo, escola, aluno }: {
  titulo: string
  escola: string
  aluno?: { nome: string; data_nascimento: string | null }
}) {
  return (
    <header>
      <p><strong>{escola}</strong></p>
      <h2>{titulo}</h2>
      {aluno && <p>Aluno <strong>{aluno.nome}</strong> · Data de nascimento {data(aluno.data_nascimento)}</p>}
    </header>
  )
}

function descreverMatricula(matricula: Matricula) {
  const partes = [matricula.turma]
  if (matricula.transferido_de) partes.push(`transferido de ${matricula.transferido_de} em ${data(matricula.inicio)}`)
  else if (matricula.inicio) partes.push(`desde ${data(matricula.inicio)}`)
  if (matricula.transferido_para) partes.push(`transferido para ${matricula.transferido_para} em ${data(matricula.fim)}`)
  else if (matricula.fim) partes.push(`saída em ${data(matricula.fim)}`)
  return partes.join(', ')
}

function Matriculas({ matriculas }: { matriculas: Matricula[] }) {
  return <p>Turmas {matriculas.map(descreverMatricula).join(' · ')}</p>
}

function DocumentoFicha({ usuario, aluno, ano }: { usuario: number; aluno: string; ano: number }) {
  const consulta = useQuery(consultaFicha(usuario, aluno, ano))
  if (consulta.isPending) return <p role="status">Carregando ficha individual…</p>
  if (consulta.isError) return <Falha mensagem="Não foi possível carregar a ficha individual." tentar={() => void consulta.refetch()} />
  const ficha: Ficha = consulta.data
  return (
    <Emissao titulo={nomeDoDocumento.ficha} faltantes={ficha.faltantes}>
      <Cabecalho titulo={`${nomeDoDocumento.ficha} · ${ficha.ano}`} escola={ficha.escola} aluno={ficha.aluno} />
      <Matriculas matriculas={ficha.matriculas} />
      <div className="tabela-documento">
        <table>
          <thead>
            <tr>
              <th scope="col">Disciplina</th>
              {ficha.bimestres.map((numero) => <th key={numero} scope="col">{numero}º bim.</th>)}
              <th scope="col">Média anual</th>
              <th scope="col">Recuperação</th>
              <th scope="col">Nota final</th>
              <th scope="col">Aulas registradas</th>
              <th scope="col">Faltas</th>
              <th scope="col">Resultado</th>
            </tr>
          </thead>
          <tbody>
            {ficha.disciplinas.map((item) => (
              <tr key={item.disciplina}>
                <th scope="row">{item.disciplina}</th>
                {ficha.bimestres.map((numero) => (
                  <td key={numero}>{decimal(item.notas.find(({ bimestre }) => bimestre === numero)?.nota ?? null)}</td>
                ))}
                <td>{decimal(item.media_anual)}</td>
                <td>{decimal(item.recuperacao)}</td>
                <td>{decimal(item.nota_final)}</td>
                <td>{item.aulas}</td>
                <td>{item.faltas}</td>
                <td>{resultado(item.resultado)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>Frequência anual {ficha.frequencia ? `${decimal(ficha.frequencia)}%` : '—'}</p>
      <p>Resultado final <strong>{ficha.saida ? `Saída em ${data(ficha.saida)}` : resultado(ficha.resultado_final)}</strong></p>
    </Emissao>
  )
}

function DocumentoAta({ usuario, turma }: { usuario: number; turma: string }) {
  const consulta = useQuery(consultaAta(usuario, turma))
  if (consulta.isPending) return <p role="status">Carregando ata…</p>
  if (consulta.isError) return <Falha mensagem="Não foi possível carregar a ata." tentar={() => void consulta.refetch()} />
  const ata: Ata = consulta.data
  return (
    <Emissao titulo={nomeDoDocumento.ata} faltantes={ata.faltantes}>
      <Cabecalho titulo={`${nomeDoDocumento.ata} · ${ata.turma} · ${ata.ano}`} escola={ata.escola} />
      <div className="tabela-documento">
        <table>
          <thead>
            <tr>
              <th scope="col">Nº</th>
              <th scope="col">Aluno</th>
              {ata.disciplinas.map(({ id, nome }) => <th key={id} scope="col">{nome}</th>)}
              <th scope="col">Resultado final</th>
            </tr>
          </thead>
          <tbody>
            {ata.alunos.map((aluno, indice) => {
              const cursando = !aluno.matricula.fim
              return (
                <tr key={aluno.id}>
                  <td>{indice + 1}</td>
                  <th scope="row">{aluno.nome}<small>{descreverMatricula(aluno.matricula)}</small></th>
                  {ata.disciplinas.map(({ id }) => {
                    const item = aluno.resultados.find(({ disciplina_id }) => disciplina_id === id)
                    return <td key={id}>{item ? `${decimal(item.nota_final)} · ${resultado(item.resultado)}` : '—'}</td>
                  })}
                  <td>{cursando ? resultado(aluno.resultado_final)
                    : aluno.matricula.transferido_para ? 'Transferido' : 'Saída'}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </Emissao>
  )
}

function DocumentoHistorico({ usuario, aluno, periodo }: { usuario: number; aluno: string; periodo: Periodo }) {
  const consulta = useQuery(consultaHistorico(usuario, aluno, periodo))
  if (consulta.isPending) return <p role="status">Carregando histórico…</p>
  if (consulta.isError) return <Falha mensagem="Não foi possível carregar o histórico." tentar={() => void consulta.refetch()} />
  const historico: Historico = consulta.data
  return (
    <Emissao titulo={nomeDoDocumento.historico} faltantes={historico.faltantes}>
      <Cabecalho titulo={nomeDoDocumento.historico} escola={historico.escola} aluno={historico.aluno} />
      {historico.anos.map((item) => (
        <section key={item.ano} aria-label={`Ano letivo ${item.ano}`}>
          <h3>Ano letivo {item.ano}</h3>
          <Matriculas matriculas={item.matriculas} />
          <div className="tabela-documento">
            <table>
              <thead>
                <tr>
                  <th scope="col">Disciplina</th>
                  <th scope="col">Nota final</th>
                  <th scope="col">Frequência</th>
                  <th scope="col">Resultado</th>
                </tr>
              </thead>
              <tbody>
                {item.disciplinas.map((disciplina) => (
                  <tr key={disciplina.disciplina}>
                    <th scope="row">{disciplina.disciplina}</th>
                    <td>{decimal(disciplina.nota_final)}</td>
                    <td>{disciplina.frequencia ? `${decimal(disciplina.frequencia)}%` : '—'}</td>
                    <td>{resultado(disciplina.resultado)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p>Resultado do ano <strong>{item.saida ? `Saída em ${data(item.saida)}` : resultado(item.resultado_final)}</strong></p>
        </section>
      ))}
      <p><small>{historico.observacao}</small></p>
    </Emissao>
  )
}
