import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { Copy, RotateCcw } from 'lucide-react'
import { Dialog, FormError } from '../../components/UI'
import { useWorkspaceMutation } from '../workspace/WorkspaceUI'
import { providerNames, recallaApi, type CloudProvider, type Privacy, type Reference, type Turn } from '../../services/recallaApi'
import { MessageText } from './MessageText'

export function RecallaMark({ size = 24 }: { size?: number }) {
  return <span className="recalla-mark" style={{ width: size, height: size }} aria-hidden="true">
    <RotateCcw size={size} strokeWidth={1.8} /><span />
  </span>
}

const terms: Record<CloudProvider, string> = {
  gemini: 'https://ai.google.dev/gemini-api/terms',
  groq: 'https://console.groq.com/docs/legal/services-agreement',
}

export function PrivacyDialog({ privacy, onClose, onSaved }: { privacy: Privacy; onClose(): void; onSaved(): void }) {
  const [providers, setProviders] = useState(privacy.cloud_providers)
  const mutation = useWorkspaceMutation()
  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void mutation.run(() => recallaApi.privacy(providers), onSaved)
  }
  return <Dialog title="Recalla AI privacy" onClose={onClose}>
    <p>Cloud AI is optional. Authorizing a provider allows Recalla to send your message and, when personal context is on, limited catalogue skills, review topics, study time, and recent turns already sent to that provider.</p>
    <p>A configured backup provider can receive a new message only if you also authorize it. Provider terms govern processing and retention. AI explanations can be mistaken. Recalla does not verify competency. A workspace may also provide a separately configured self-hosted Ollama service.</p>
    <p>Recalla stores conversations in StillSkilled until you delete them. AI privacy is separate from research participation.</p>
    <form onSubmit={save} className="form-stack">
      {(['gemini', 'groq'] as const).map((provider) => <div className="recalla-consent" key={provider}>
        <label className="switch-row">
          <span>Allow {providerNames[provider]}</span>
          <input type="checkbox" checked={providers.includes(provider)} onChange={(event) => {
            setProviders((current) => event.target.checked ? [...current, provider] : current.filter((name) => name !== provider))
          }} />
        </label>
        {provider === 'gemini' && <p className="field-hint">On Google’s free tier, submitted content and responses may be used to improve its products. Use nonsensitive inputs.</p>}
        <a className="text-link" href={terms[provider]} target="_blank" rel="noreferrer">{providerNames[provider]} terms</a>
      </div>)}
      <FormError error={mutation.error} />
      <div className="dialog-actions">
        <button type="button" onClick={onClose} className="button secondary">Cancel</button>
        <button className="button primary" disabled={mutation.pending}>Save AI privacy settings</button>
      </div>
    </form>
  </Dialog>
}

function SourceLink({ item }: { item: Reference }) {
  if (item.external) {
    if (!/^https:\/\/[^@/\s]+\//i.test(item.href)) return null
    return <a href={item.href} target="_blank" rel="noreferrer">{item.label}</a>
  }
  if (!/^\/(?:skills(?:\/\d+)?|analytics|practice|learning|assessments\/(?:attempts\/\d+\/result\/|adaptive\/\d+))$/.test(item.href)) return null
  return <Link to={item.href}>{item.label}</Link>
}

function Exercise({ turn, conversation, update, blocked }: { turn: Turn; conversation: string; update(turn: Turn): void; blocked: boolean }) {
  const [attempt, setAttempt] = useState('')
  const mutation = useWorkspaceMutation()
  function reveal(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!attempt.trim() || blocked) return
    void mutation.run(() => recallaApi.reveal(conversation, turn.id), update)
  }
  const reply = turn.reply!
  return <section className="recalla-exercise">
    <h3>{reply.mode === 'rules' ? 'Informal practice' : 'AI-generated practice · Unverified'}</h3>
    <MessageText text={reply.exercise ?? ''} />
    {reply.explanation ? <><h4>Suggested explanation</h4><MessageText text={reply.explanation} /></>
      : <form className="form-stack" onSubmit={reveal}>
        <label>Try an answer<textarea rows={2} maxLength={1600} value={attempt} onChange={(event) => setAttempt(event.target.value)} disabled={blocked} /></label>
        <FormError error={mutation.error} />
        <button className="button secondary compact" disabled={!attempt.trim() || blocked || mutation.pending}>Reveal explanation</button>
      </form>}
  </section>
}

export function TurnCard({ turn, conversation, update, retry, blocked }: {
  turn: Turn; conversation: string; update(turn: Turn): void; retry(turn: Turn): void; blocked: boolean
}) {
  const [copyState, setCopyState] = useState('')
  const reply = turn.reply
  async function copy() {
    if (!reply) return
    try {
      await navigator.clipboard.writeText(reply.text)
      setCopyState('Copied')
    } catch {
      setCopyState('Copy unavailable')
    }
  }
  return <article className="recalla-turn" aria-label="Conversation turn">
    <div className="recalla-user-text"><span>You</span><p>{turn.text}</p></div>
    <div className="recalla-reply">
      <div className="recalla-reply-head"><RecallaMark size={20} /><strong>Recalla</strong>
        {reply && <span className="badge neutral">{reply.mode === 'cloud' ? 'Cloud AI' : reply.mode === 'local' ? 'Local AI' : 'Rule-based guidance'}</span>}
        {reply?.provider && <span className="field-hint">{providerNames[reply.provider]}</span>}
      </div>
      {turn.status === 'pending' && <p role="status">Preparing your reply…</p>}
      {turn.status === 'failed' && <div>
        <p>This reply could not be finished.</p>
        <button className="button secondary compact" disabled={blocked} onClick={() => retry(turn)}><RotateCcw size={14} /> Retry reply</button>
      </div>}
      {reply && <>
        <MessageText text={reply.text} />
        {reply.mode === 'rules' && ['provider_unavailable', 'daily_limit', 'busy', 'cooldown', 'timeout'].includes(reply.fallback_reason ?? '')
          && <p className="field-hint">A generative reply was unavailable for this message.</p>}
        {reply.facts.length > 0 && <details className="recalla-evidence" open>
          <summary>StillSkilled context</summary>
          <dl>{reply.facts.map((fact, index) => <div key={index}><dt>{fact.kind}</dt><dd>{fact.text}</dd></div>)}</dl>
        </details>}
        {reply.references.length > 0 && <ul className="recalla-references">{reply.references.map((ref) =>
          <li key={ref.href}><SourceLink item={ref} /></li>,
        )}</ul>}
        {reply.exercise && <Exercise turn={turn} conversation={conversation} update={update} blocked={blocked} />}
        <div className="recalla-copy"><button className="button secondary compact" onClick={() => void copy()}><Copy size={14} /> Copy response</button><span role="status">{copyState}</span></div>
      </>}
    </div>
  </article>
}
