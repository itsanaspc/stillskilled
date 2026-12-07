import { Link, Navigate, Outlet, useLocation } from 'react-router'
import { useAuth } from '../hooks/useAuth'

export function RequireAuth() {
  const { state, restore } = useAuth()
  const { pathname, search, hash } = useLocation()
  if (state.status === 'loading') return <main className="startup"><p role="status" className="loading"><span /> Checking your session…</p></main>
  if (state.status === 'unavailable') return <main className="startup"><section className="panel">
    <h1>Account service unavailable</h1><p role="alert">{state.message}</p>
    <button className="button primary" onClick={() => void restore()}>Retry session check</button><Link className="text-link" to="/">Return home</Link>
  </section></main>
  if (state.status === 'anonymous') return <Navigate to="/login" replace state={{ returnTo: pathname + search + hash }} />
  return <Outlet />
}
