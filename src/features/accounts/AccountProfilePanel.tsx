import { useState, type FormEvent } from 'react'
import { FormError, Panel } from '../../components/UI'
import { brandCopy } from '../../config/brandCopy'
import { useAuth } from '../../hooks/useAuth'
import { useWorkspaceQuery } from '../../hooks/useWorkspaceQuery'
import { mutate } from '../../services/apiClient'
import { useWorkspaceMutation } from '../workspace/WorkspaceUI'
import type { AccountProfile } from '../../services/authApi'

export function AccountProfilePanel({ profile }: { profile: AccountProfile }) {
  const { updateProfile } = useAuth()
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [saved, setSaved] = useState(false)
  const delivery = useWorkspaceQuery<{ enabled: boolean }>(profile.email_verified ? null : 'auth/account-email/')
  const verify = useWorkspaceMutation()
  const [sent, setSent] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending) return
    const fields = new FormData(event.currentTarget)
    setSaved(false)
    setError('')
    setPending(true)
    try {
      await updateProfile({
        first_name: String(fields.get('first_name')),
        last_name: String(fields.get('last_name')),
        job_title: String(fields.get('job_title')),
        company: String(fields.get('company')),
        bio: String(fields.get('bio')),
      })
      setSaved(true)
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Your profile could not be updated.')
    } finally {
      setPending(false)
    }
  }

  return <Panel title="Account profile" description={'These details are saved to your ' + brandCopy.name + ' account. Demo activity uses a separate local alias.'}>
    <form className="form-stack" onSubmit={submit}>
      <label>Account email<input type="email" readOnly value={profile.email} /></label>
      <p className="field-hint">{profile.email_verified ? 'Email verified' : 'Email verification pending'}</p>
      {!profile.email_verified && delivery.data?.enabled && <div>
        <button type="button" className="button secondary" disabled={verify.pending} onClick={() => void verify.run(
          () => mutate('auth/email-verification/request/', 'POST'), () => setSent(true),
        )}>Send verification link</button>
        <FormError error={verify.error} />
        {sent && <p className="field-hint" role="status">Check your email for a verification link.</p>}
      </div>}
      <FormError error={delivery.error ?? ''} />
      <div className="two-col">
        <label>First name<input name="first_name" autoComplete="given-name" defaultValue={profile.first_name} maxLength={80} /></label>
        <label>Last name<input name="last_name" autoComplete="family-name" defaultValue={profile.last_name} maxLength={80} /></label>
        <label>Job title<input name="job_title" autoComplete="organization-title" defaultValue={profile.job_title} maxLength={120} /></label>
        <label>Company<input name="company" autoComplete="organization" defaultValue={profile.company} maxLength={120} /></label>
      </div>
      <label>Bio<textarea name="bio" rows={3} defaultValue={profile.bio} maxLength={600} /></label>
      <FormError error={error} />
      {saved && <p className="success-note" role="status">Account profile saved.</p>}
      <button className="button primary" disabled={pending}>{pending ? 'Saving account profile…' : 'Save account profile'}</button>
    </form>
  </Panel>
}
