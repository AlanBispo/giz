import { lazy, Suspense } from 'react'
import { Link, Navigate, Route, Routes } from 'react-router'

import { Atividades } from '../features/atividades/components/Atividades'
import { Inicio } from '../features/contas/components/Inicio'
import { Login } from '../features/contas/components/Login'
import { useSessao } from '../features/contas/hooks/useSessao'
import { perfis } from '../features/contas/types'
import { AreaEscolar } from '../features/escola/components/AreaEscolar'
import { Frequencia } from '../features/frequencia/components/Frequencia'
import { Materiais } from '../features/materiais/components/Materiais'
import { ConsultaNotas } from '../features/notas/components/ConsultaNotas'
import { LancamentoNotas } from '../features/notas/components/LancamentoNotas'

const Acompanhamento = lazy(() => import('../features/responsaveis/components/Acompanhamento'))
const GestaoResponsaveis = lazy(() => import('../features/responsaveis/components/GestaoResponsaveis'))
const Boletim = lazy(() => import('../features/boletim/components/Boletim'))
const Avisos = lazy(() => import('../features/avisos/components/Avisos'))
const Calendario = lazy(() => import('../features/calendario/components/Calendario'))
const ResultadoAnual = lazy(() => import('../features/fechamento/components/ResultadoAnual'))
const Diario = lazy(() => import('../features/diario/components/Diario'))
const Documentos = lazy(() => import('../features/secretaria/components/Documentos'))
const PainelDaCoordenacao = lazy(() => import('../features/pendencias/components/PainelDaCoordenacao'))
const PainelDaDiretoria = lazy(() => import('../features/indicadores/components/PainelDaDiretoria'))
const ProvaOnline = lazy(() => import('../features/provas/components/ProvaOnline'))

export function RotasDaConta() {
  const sessao = useSessao()

  if (sessao.isPending) {
    return <p role="status">Verificando a sessão…</p>
  }

  if (sessao.isError) {
    return (
      <>
        <p role="alert">Não foi possível verificar a sessão.</p>
        <button type="button" onClick={() => void sessao.refetch()} disabled={sessao.isFetching}>
          Tentar novamente
        </button>
      </>
    )
  }

  const usuario = sessao.data
  const destino = usuario ? `/${usuario.perfil}` : '/login'
  const diretoria = usuario?.perfil === 'diretoria'
  const responsavel = usuario?.perfil === 'responsavel'
  const podeGerir = diretoria || usuario?.perfil === 'coordenacao'
  const podeVerAtividades = usuario?.perfil === 'professor' || usuario?.perfil === 'aluno'
  const podeConsultarNotas = podeGerir || usuario?.perfil === 'aluno'
  const podeVerAvisos = podeConsultarNotas || responsavel
  const professor = usuario?.perfil === 'professor'
  const podeVerResultado = podeConsultarNotas || professor
  const modoFrequencia = usuario?.perfil === 'professor' ? 'chamada' : podeGerir ? 'turma' : 'faltas'

  return (
    <Routes>
      <Route path="login" element={usuario ? <Navigate to={destino} replace /> : <Login />} />
      <Route path="escola/*" element={podeGerir
        ? <AreaEscolar inicio={destino} diretoria={diretoria} />
        : <Navigate to={destino} replace />} />
      <Route path="atividades" element={usuario && podeVerAtividades
        ? <Atividades key={usuario.id} usuario={usuario.id} professor={usuario.perfil === 'professor'} inicio={destino} />
        : <Navigate to={destino} replace />} />
      <Route path="materiais" element={usuario && podeVerAtividades
        ? <Materiais key={usuario.id} usuario={usuario.id} professor={usuario.perfil === 'professor'} inicio={destino} />
        : <Navigate to={destino} replace />} />
      <Route path="notas" element={usuario && podeConsultarNotas
        ? <ConsultaNotas key={usuario.id} usuario={usuario.id} gestao={podeGerir} inicio={destino} />
        : <Navigate to={destino} replace />} />
      <Route path="boletim" element={usuario && podeConsultarNotas
        ? <Suspense fallback={<p role="status">Carregando boletim…</p>}>
          <Boletim key={usuario.id} usuario={usuario.id} gestao={podeGerir} inicio={destino} />
        </Suspense>
        : <Navigate to={destino} replace />} />
      <Route path="resultado-anual" element={usuario && podeVerResultado
        ? <Suspense fallback={<p role="status">Carregando resultado anual…</p>}>
          <ResultadoAnual key={usuario.id} usuario={usuario.id} diretoria={diretoria} inicio={destino}
            modo={professor ? 'professor' : podeGerir ? 'gestao' : 'aluno'} />
        </Suspense>
        : <Navigate to={destino} replace />} />
      <Route path="documentos" element={usuario && podeGerir
        ? <Suspense fallback={<p role="status">Carregando documentos…</p>}>
          <Documentos key={usuario.id} usuario={usuario.id} inicio={destino} />
        </Suspense>
        : <Navigate to={destino} replace />} />
      <Route path="painel-coordenacao" element={usuario && podeGerir
        ? <Suspense fallback={<p role="status">Carregando painel…</p>}>
          <PainelDaCoordenacao key={usuario.id} usuario={usuario.id} inicio={destino} />
        </Suspense>
        : <Navigate to={destino} replace />} />
      <Route path="painel-diretoria" element={usuario && diretoria
        ? <Suspense fallback={<p role="status">Carregando painel…</p>}>
          <PainelDaDiretoria key={usuario.id} usuario={usuario.id} inicio={destino} />
        </Suspense>
        : <Navigate to={destino} replace />} />
      <Route path="acompanhamento" element={usuario && responsavel
        ? <Suspense fallback={<p role="status">Carregando acompanhamento…</p>}>
          <Acompanhamento key={usuario.id} usuario={usuario.id} inicio={destino} />
        </Suspense>
        : <Navigate to={destino} replace />} />
      <Route path="vinculos-responsaveis" element={usuario && diretoria
        ? <Suspense fallback={<p role="status">Carregando vínculos…</p>}>
          <GestaoResponsaveis key={usuario.id} usuario={usuario.id} inicio={destino} />
        </Suspense>
        : <Navigate to={destino} replace />} />
      <Route path="avisos/:avisoId?" element={usuario && podeVerAvisos
        ? <Suspense fallback={<p role="status">Carregando avisos…</p>}>
          <Avisos key={usuario.id} usuario={usuario.id} gestao={podeGerir} inicio={destino} />
        </Suspense>
        : <Navigate to={destino} replace />} />
      <Route path="calendario" element={usuario && !responsavel
        ? <Suspense fallback={<p role="status">Carregando calendário…</p>}>
          <Calendario key={usuario.id} usuario={usuario.id} gestao={podeGerir} inicio={destino} />
        </Suspense>
        : <Navigate to={destino} replace />} />
      <Route path="diario" element={usuario && (podeGerir || usuario.perfil === 'professor')
        ? <Suspense fallback={<p role="status">Carregando diário…</p>}>
          <Diario key={usuario.id} usuario={usuario.id} professor={usuario.perfil === 'professor'} inicio={destino} />
        </Suspense>
        : <Navigate to={destino} replace />} />
      <Route path="frequencia" element={usuario && !responsavel
        ? <Frequencia key={usuario.id} usuario={usuario.id} modo={modoFrequencia} inicio={destino} />
        : <Navigate to={destino} replace />} />
      <Route path="provas/:publicacaoId" element={usuario && podeVerAtividades
        ? <Suspense fallback={<p role="status">Carregando prova…</p>}>
          <ProvaOnline key={usuario.id} usuario={usuario.id} professor={professor} />
        </Suspense>
        : <Navigate to={destino} replace />} />
      <Route path="notas/:publicacaoId" element={usuario?.perfil === 'professor'
        ? <LancamentoNotas key={usuario.id} usuario={usuario.id} />
        : <Navigate to={destino} replace />} />
      {Object.keys(perfis).map((perfil) => (
        <Route
          key={perfil}
          path={perfil}
          element={usuario?.perfil === perfil
            ? <>
                <Inicio usuario={usuario} />
                {podeGerir && <p><Link to="/escola">Gestão escolar</Link></p>}
                {podeVerAtividades && <p><Link to="/atividades">Atividades e provas</Link></p>}
                {podeVerAtividades && <p><Link to="/materiais">Materiais de apoio</Link></p>}
                {podeConsultarNotas && <p><Link to="/notas">{podeGerir ? 'Notas da escola' : 'Minhas notas'}</Link></p>}
                {podeConsultarNotas && <p><Link to="/boletim">{podeGerir ? 'Boletim por turma' : 'Meu boletim'}</Link></p>}
                {podeVerResultado && <p><Link to="/resultado-anual">{professor ? 'Recuperação' : 'Resultado anual'}</Link></p>}
                {podeGerir && <p><Link to="/painel-coordenacao">Painel da coordenação</Link></p>}
                {diretoria && <p><Link to="/painel-diretoria">Painel da diretoria</Link></p>}
                {podeGerir && <p><Link to="/documentos">Documentos da secretaria</Link></p>}
                {diretoria && <p><Link to="/vinculos-responsaveis">Vínculos de responsáveis</Link></p>}
                {responsavel && <p><Link to="/acompanhamento">Acompanhamento escolar</Link></p>}
                {podeVerAvisos && <p><Link to="/avisos">Avisos escolares</Link></p>}
                {!responsavel && <p><Link to="/calendario">Calendário escolar</Link></p>}
                {(podeGerir || usuario.perfil === 'professor') && <p><Link to="/diario">Diário de classe</Link></p>}
                {!responsavel && <p><Link to="/frequencia">{modoFrequencia === 'chamada' ? 'Chamada'
                  : modoFrequencia === 'turma' ? 'Frequência por turma' : 'Minhas faltas'}</Link></p>}
              </>
            : <Navigate to={destino} replace />}
        />
      ))}
      <Route path="*" element={<Navigate to={destino} replace />} />
    </Routes>
  )
}
