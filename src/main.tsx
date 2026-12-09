import { StrictMode, Suspense, lazy, useEffect } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, Navigate, Route, Routes, useLocation, useNavigationType, useParams } from 'react-router'
import { DemoProvider } from './context/DemoContext'
import { brandCopy } from './config/brandCopy'
import { AuthProvider } from './context/AuthContext'
import { useAuth } from './hooks/useAuth'
import { AppLayout } from './layouts/AppLayout'
import { RecallaProvider } from './features/recalla/RecallaContext'
import { PublicLayout } from './layouts/PublicLayout'
import { RequireAuth } from './layouts/RequireAuth'
import './styles.css'
import './public.css'

const Landing = lazy(() => import('./pages/Landing'))
const Dashboard = lazy(() => import('./pages/Dashboard'))
const Skills = lazy(() => import('./pages/Skills'))
const SkillDetail = lazy(() => import('./pages/SkillDetail'))
const Assessments = lazy(() => import('./pages/Assessments'))
const AssessmentRun = lazy(() => import('./pages/AssessmentRun'))
const DemoAssessments = lazy(() => import('./pages/DemoAssessments'))
const LiveAssessment = lazy(() => import('./pages/LiveAssessment'))
const LiveAssessmentRun = lazy(() => import('./pages/LiveAssessmentRun'))
const LiveAssessmentResult = lazy(() => import('./pages/LiveAssessmentResult'))
const Practice = lazy(() => import('./pages/Practice'))
const Learning = lazy(() => import('./pages/Learning'))
const Analytics = lazy(() => import('./pages/Analytics'))

const AdaptiveAssessment = lazy(() => import('./pages/AdaptiveAssessment'))
const Passport = lazy(() => import('./pages/Passport'))
const DemoAnalytics = lazy(() => import('./pages/DemoAnalytics'))
const DemoPassport = lazy(() => import('./pages/DemoPassport'))
const Organisation = lazy(() => import('./pages/Organisation'))
const Settings = lazy(() => import('./pages/Settings'))
const Auth = lazy(() => import('./pages/Auth'))
const AccountEmail = lazy(() => import('./pages/AccountEmail'))

function ScrollManager() {
  const { pathname, hash } = useLocation()
  const navigation = useNavigationType()
  useEffect(() => {
    if (hash) {
      const target = () => document.getElementById(hash.slice(1))
      const scroll = () => target()?.scrollIntoView()
      if (target()) { scroll(); return }
      const observer = new MutationObserver(() => {
        if (target()) { scroll(); observer.disconnect() }
      })
      observer.observe(document.body, { childList: true, subtree: true })
      return () => observer.disconnect()
    }
    if (navigation !== 'POP') window.scrollTo(0, 0)
  }, [pathname, hash, navigation])
  return null
}

function AssessmentRoute() {
  const { id = '' } = useParams()
  const { search } = useLocation()
  if (/^[1-9]\d*$/.test(id)) return <LiveAssessment />
  return <Navigate to={'/assessments/demo/' + encodeURIComponent(id) + search} replace />
}

function WorkspaceLayout() {
  const { state } = useAuth()
  if (state.status !== 'authenticated') return null
  return <DemoProvider key={state.user.id} accountId={state.user.id}><RecallaProvider><AppLayout /></RecallaProvider></DemoProvider>
}

createRoot(document.getElementById('root')!).render(
  <StrictMode><BrowserRouter><AuthProvider><ScrollManager />
    <Suspense fallback={<main className="startup"><p role="status" className="loading"><span /> Loading {brandCopy.name}…</p></main>}>
      <Routes>
        <Route element={<PublicLayout />}>
          <Route index element={<Landing />} />
          <Route path="login" element={<Auth key="login" mode="login" />} />
          <Route path="register" element={<Auth key="register" mode="register" />} />
          <Route path="forgot-password" element={<AccountEmail key="forgot" mode="request" />} />
          <Route path="verify-email" element={<AccountEmail key="verify" mode="verify" />} />
          <Route path="reset-password" element={<AccountEmail key="reset" mode="reset" />} />
          <Route path="*" element={<section className="wrap not-found"><h1>Page unavailable</h1><p>Check the address or return to your {brandCopy.name} workspace.</p><Link className="button primary" to="/dashboard">Open workspace</Link></section>} />
        </Route>
        <Route element={<RequireAuth />}>
          <Route element={<WorkspaceLayout />}>
            <Route path="dashboard" element={<Dashboard />} />
            <Route path="skills" element={<Skills />} />
            <Route path="skills/:id" element={<SkillDetail />} />
            <Route path="assessments" element={<Assessments />} />
            <Route path="assessments/:id" element={<AssessmentRoute />} />
            <Route path="assessments/attempts/:id" element={<LiveAssessmentRun />} />
            <Route path="assessments/attempts/:id/result" element={<LiveAssessmentResult />} />
            <Route path="assessments/adaptive/:id" element={<AdaptiveAssessment />} />
            <Route path="assessments/demo" element={<DemoAssessments />} />
            <Route path="assessments/demo/:id" element={<AssessmentRun />} />
            <Route path="practice" element={<Practice />} />
            <Route path="learning" element={<Learning />} />
            <Route path="analytics" element={<Analytics />} />
            <Route path="recalla/:id?" element={<></>} />
            <Route path="analytics/demo" element={<DemoAnalytics />} />
            <Route path="passport" element={<Passport />} />
            <Route path="passport/demo" element={<DemoPassport />} />
            <Route path="organisation" element={<Organisation />} />
            <Route path="organisation/join" element={<Organisation />} />
            <Route path="organisation/:orgId/:section?" element={<Organisation />} />
            <Route path="settings" element={<Settings />} />
          </Route>
        </Route>
      </Routes>
    </Suspense>
  </AuthProvider></BrowserRouter></StrictMode>,
)
