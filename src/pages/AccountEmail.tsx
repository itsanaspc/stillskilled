import { useState, type FormEvent } from 'react'
import { KeyRound } from 'lucide-react'
import { Link, useLocation, useNavigate } from 'react-router'
import { DemoNote, FormError } from '../components/UI'
import { useAuth } from '../hooks/useAuth'
import { useWorkspaceQuery } from '../hooks/useWorkspaceQuery'
import { describeError, mutate } from '../services/apiClient'

type Mode = 'request' | 'reset' | 'verify'

export default function AccountEmail({ mode }: { mode: Mode }) {
  const location = useLocation()
  const navigate = useNavigate()
  const { restore } = useAuth()
  const availability = useWorkspaceQuery<{ enabled: boolean }>('auth/account-email/')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [pending, setPending] = useState(false)
  const fragment = new URLSearchParams(location.hash.slice(1))
  const account = fragment.get('account')
  const token = fragment.get('token')
  const hasLink = Boolean(account && token)
  const title = mode === 'request' ? 'Password recovery' : mode === 'reset' ? 'Reset password' : 'Verify your email'

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending) return
    const fields = new FormData(event.currentTarget)
    const password = String(fields.get('password') ?? '')
    if (mode === 'reset' && password !== fields.get('confirm')) {
      setError('The passwords must match.')
      return
    }
    setPending(true)
    setError('')
    try {
      if (mode === 'request') {
        await mutate('auth/password-recovery/request/', 'POST', { email: fields.get('email') })
        setNotice('If the account is eligible, check your email for a link.')
      } else {
        await mutate(mode === 'reset' ? 'auth/password-recovery/confirm/' : 'auth/email-verification/confirm/', 'POST', {
          account, token, ...(mode === 'reset' ? { password } : {}),
        })
        navigate(location.pathname, { replace: true })
        setNotice(mode === 'reset' ? 'Password updated. Sign in with your new password.' : 'Your email is verified.')
        await restore()
      }
    } catch (failure) {
      setError(describeError(failure))
    } finally {
      setPending(false)
    }
  }

  return <section className="auth-wrap"><div className="panel auth-card">
    <span className="section-icon"><KeyRound size={22} aria-hidden="true" /></span><h1>{title}</h1>
    {availability.loading && <p role="status">Checking email availability…</p>}
    <FormError error={availability.error ?? ''} />
    {availability.data && !availability.data.enabled && <DemoNote>Password recovery and email verification are unavailable until email delivery is configured.</DemoNote>}
    {notice && <p role="status" className="success-note">{notice}</p>}
    {availability.data?.enabled && !notice && (mode === 'request' || hasLink ? <form className="form-stack" onSubmit={(event) => void submit(event)}>
      {mode === 'request' && <label>Account email<input name="email" type="email" autoComplete="username" maxLength={254} required /></label>}
      {mode === 'reset' && <>
        <label>New password<input name="password" type="password" autoComplete="new-password" minLength={12} maxLength={128} required /></label>
        <label>Confirm new password<input name="confirm" type="password" autoComplete="new-password" minLength={12} maxLength={128} required /></label>
      </>}
      <FormError error={error} />
      <button className="button primary" disabled={pending}>{pending ? 'Submitting…' : mode === 'request' ? 'Request recovery link' : mode === 'reset' ? 'Save new password' : 'Confirm email'}</button>
    </form> : <p>Open the link from your account email to continue.</p>)}
    <div className="auth-links"><Link to="/login" state={location.state}>Return to login</Link></div>
  </div></section>
}

