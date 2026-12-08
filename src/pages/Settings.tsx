import { useState, type FormEvent } from 'react'
import { RotateCcw } from 'lucide-react'
import { DemoNote, Dialog, FormError, PageHeader, Panel } from '../components/UI'
import { useDemo, useDemoAction } from '../hooks/useDemo'
import { useAuth } from '../hooks/useAuth'
import { AccountProfilePanel } from '../features/accounts/AccountProfilePanel'
import { ResearchParticipationPanel } from '../features/accounts/ResearchParticipationPanel'
import type { Preferences, Theme } from '../types/domain'

export default function Settings() {
  const { state: authState } = useAuth()
  const { state, storageError } = useDemo()
  const { pending, error, run } = useDemoAction()
  const [alias, setAlias] = useState(state.preferences.alias)
  const [status, setStatus] = useState('')
  const [reset, setReset] = useState(false)
  const [validation, setValidation] = useState('')
  const prefs = state.preferences

  async function save(preferences: Partial<Preferences>) {
    setStatus('')
    if (await run({ type: 'preferences', preferences })) setStatus('Preferences saved on this browser.')
  }

  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const name = alias.trim()
    if (name.length < 2) { setValidation('Enter a display alias with at least two characters.'); return }
    setValidation('')
    await save({ alias: name })
  }

  return <>
    <PageHeader title="Settings" description="Manage your account, appearance and local demo preferences." />
    {authState.status === 'authenticated' && <AccountProfilePanel key={authState.user.id} profile={authState.user} />}
    {authState.status === 'authenticated' && <ResearchParticipationPanel key={'research-' + authState.user.id} />}
    <DemoNote>Use a fictional alias in the demo. Notification and privacy preferences apply to the local preview.</DemoNote>
    <FormError error={storageError} />
    {status && <p className="success-note" role="status">{status}</p>}
    {!reset && <FormError error={error} />}
    <div className="two-col">
      <Panel title="Demo profile" description="The display alias appears in your demo passport.">
        <form className="form-stack" onSubmit={saveProfile}><label>Display alias<input required minLength={2} maxLength={40} value={alias} onChange={(event) => setAlias(event.target.value)} /></label>
          <FormError error={validation} /><button className="button primary" disabled={pending}>Save profile</button></form>
      </Panel>
      <Panel title="Appearance" description="Changes apply immediately and persist on this browser.">
        <div className="form-stack"><label htmlFor="theme-setting">Theme</label><select id="theme-setting" value={prefs.theme} disabled={pending} onChange={(event) => void save({ theme: event.target.value as Theme })}><option value="light">Light</option><option value="dark">Dark</option><option value="system">Use system setting</option></select></div>
      </Panel>
      <Panel title="Notification preferences" description="Preview reminder settings. This demo sends no notifications.">
        <label className="switch-row"><span><strong>Practice reminders</strong><small>Preference for upcoming refresh tasks</small></span><input type="checkbox" checked={prefs.reminders} disabled={pending} onChange={(event) => void save({ reminders: event.target.checked })} /></label>
        <label className="switch-row"><span><strong>Weekly summary</strong><small>Preference for activity summaries</small></span><input type="checkbox" checked={prefs.weeklySummary} disabled={pending} onChange={(event) => void save({ weeklySummary: event.target.checked })} /></label>
      </Panel>
      <Panel title="Privacy preferences" description="Preview a future sharing option using browser-local demo preferences.">
        <label className="switch-row"><span><strong>Include activity in a shared profile</strong><small>Preference for future passport sharing</small></span><input type="checkbox" checked={prefs.showActivity} disabled={pending} onChange={(event) => void save({ showActivity: event.target.checked })} /></label>
      </Panel>
    </div>
    <Panel title="Reset demo data" description="Restore browser-local examples and preferences. Your tracked skills, practice and evidence are stored separately."
      action={<button className="button secondary destructive-text" onClick={() => setReset(true)}><RotateCcw size={16} /> Reset demo data</button>}><></></Panel>
    {reset && <Dialog title="Reset demo workspace?" onClose={() => setReset(false)}>
      <p>Your local demo changes will be replaced with a fresh copy of the sample data.</p>
      <FormError error={error} /><div className="dialog-actions"><button className="button secondary" onClick={() => setReset(false)}>Cancel</button><button className="button danger" disabled={pending} onClick={async () => {
        const data = await run({ type: 'reset' })
        if (data) { setAlias(data.preferences.alias); setValidation(''); setReset(false); setStatus('Demo workspace restored.') }
      }}>Restore sample data</button></div>
    </Dialog>}
  </>
}
