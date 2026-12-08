import { useState, type FormEvent } from 'react'
import { KeyRound } from 'lucide-react'
import { Link, Navigate, useLocation } from 'react-router'
import { DemoNote, FormError } from '../components/UI'
import { brandCopy } from '../config/brandCopy'
import { useAuth } from '../hooks/useAuth'

type Mode = 'login' | 'register' | 'forgot'

export default function Auth({ mode }: { mode: Mode }) {
  const { state, login, register, restore } = useAuth()
  const location = useLocation()
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const registering = mode === 'register'
  const candidate = (location.state as { returnTo?: unknown } | null)?.returnTo
  const destination = typeof candidate === 'string' && /^\/(?![/\\])/.test(candidate) ? candidate : '/dashboard'

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending) return
    const form = event.currentTarget
    const fields = new FormData(form)
    const email = String(fields.get('email'))
    const password = String(fields.get('password'))
    if (registering && password !== fields.get('confirm')) {
      setError('The passwords must match.')
      return
    }
    setError('')
    setPending(true)
    try {
      if (registering) await register({
        email, password, first_name: String(fields.get('first_name')), last_name: String(fields.get('last_name')),
      })
      else await login(email, password)
      form.reset()
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Your request could not be completed.')
    } finally {
      setPending(false)
    }
  }

  if (mode === 'forgot') return <section className="auth-wrap"><div className="panel auth-card">
    <span className="section-icon"><KeyRound size={22} /></span><h1>Password recovery</h1>
    <DemoNote>Password recovery and email verification are unavailable until email delivery is configured.</DemoNote>
    <div className="auth-links"><Link to="/login" state={location.state}>Return to login</Link></div>
  </div></section>
  if (state.status === 'authenticated') return <Navigate to={destination} replace />

  return <section className="auth-wrap"><div className="panel auth-card">
    <span className="section-icon"><KeyRound size={22} /></span><h1>{registering ? 'Create an account' : 'Log in to ' + brandCopy.name}</h1>
    <p>{registering ? 'Create a ' + brandCopy.name + ' account to track skills and practice.' : 'Use your account to access your ' + brandCopy.name + ' workspace.'}</p>
    {registering && <DemoNote>Email verification is unavailable. Use an address you can remember for sign-in.</DemoNote>}
    {state.status === 'loading' ? <p role="status" className="loading"><span /> Checking your session…</p>
      : state.status === 'unavailable' ? <div className="form-stack"><FormError error={state.message} /><button className="button secondary" onClick={() => void restore()}>Retry session check</button></div>
      : <form className="form-stack" onSubmit={submit}>
        {registering && <div className="two-col">
          <label>First name<input name="first_name" autoComplete="given-name" maxLength={80} required /></label>
          <label>Last name<input name="last_name" autoComplete="family-name" maxLength={80} required /></label>
        </div>}
        <label>Email address<input name="email" type="email" autoComplete="username" maxLength={254} required /></label>
        <label>Password<input name="password" type="password" autoComplete={registering ? 'new-password' : 'current-password'} minLength={registering ? 12 : undefined} maxLength={128} required /></label>
        {registering && <><label>Confirm password<input name="confirm" type="password" autoComplete="new-password" minLength={12} maxLength={128} required /></label><p className="field-hint">Use at least 12 characters.</p></>}
        <FormError error={error} />
        <button className="button primary" disabled={pending}>{pending ? (registering ? 'Creating account…' : 'Signing in…') : registering ? 'Create account' : 'Log in'}</button>
      </form>}
    <div className="auth-links">{registering ? <Link to="/login" state={location.state}>Return to login</Link> : <><Link to="/register" state={location.state}>Create account</Link><Link to="/forgot-password" state={location.state}>Forgot password?</Link></>}</div>
  </div></section>
}
