import { useEffect, useLayoutEffect, useRef, useState, type FormEvent, type Ref } from 'react'
import { BookOpen, Brain, CalendarDays, ChartNoAxesCombined, ChevronDown, CircleHelp, ListChecks, LockKeyhole, Maximize2, Minimize2, Pencil, Plus, Send, Trash2, X } from 'lucide-react'
import { Dialog, FormError } from '../components/UI'
import { PrivacyDialog, RecallaMark, TurnCard } from '../features/recalla/RecallaCards'
import { ConfirmAction, Pager, QueryView, useWorkspaceMutation } from '../features/workspace/WorkspaceUI'
import { useWorkspaceQuery } from '../hooks/useWorkspaceQuery'
import { describeError, request } from '../services/apiClient'
import type { useRecallaStatus } from '../features/recalla/useRecallaStatus'
import { recallaApi, recallaPath, type AssessmentReference, type Conversation, type Intent, type Message, type Privacy, type Turn } from '../services/recallaApi'
import { getAllWorkspacePages, workspacePath } from '../services/workspaceApi'
import type { Page, TrackedSkill } from '../types/workspace'
import './recalla.css'

const actions = [
  { intent: 'recall', label: 'Recall a skill', prompt: 'Give me a short refresher and an example.', icon: Brain },
  { intent: 'progress', label: 'Analyse my skills', prompt: 'Summarize my recorded progress.', icon: ChartNoAxesCombined },
  { intent: 'plan', label: 'Plan my learning', prompt: 'What should I study next?', icon: CalendarDays },
  { intent: 'challenge', label: 'Challenge me', prompt: 'Give me an informal active recall exercise.', icon: ListChecks },
  { intent: 'explain', label: 'Explain a concept', prompt: '', icon: CircleHelp },
  { intent: 'review', label: 'Identify weak areas', prompt: 'Which assessed topics would benefit from review?', icon: BookOpen },
] as const

type Submission = { chat?: string; message: Message }

function positiveNumber(value: string | null) {
  const id = Number(value)
  return Number.isSafeInteger(id) && id > 0 ? id : null
}

function RenameDialog({ chat, close, saved }: { chat: Conversation; close(): void; saved(): void }) {
  const [title, setTitle] = useState(chat.title)
  const mutation = useWorkspaceMutation()
  function rename(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (title.trim()) void mutation.run(() => recallaApi.rename(chat.id, title.trim()), saved)
  }
  return <Dialog title="Rename conversation" onClose={close}>
    <form className="form-stack" onSubmit={rename}>
      <label>Conversation name<input value={title} maxLength={80} onChange={(event) => setTitle(event.target.value)} /></label>
      <FormError error={mutation.error} />
      <div className="dialog-actions"><button type="button" className="button secondary" onClick={close}>Cancel</button>
        <button className="button primary" disabled={!title.trim() || mutation.pending}>Save name</button></div>
    </form>
  </Dialog>
}

function promptContext(params: URLSearchParams | null) {
  const action = actions.find((item) => item.intent === params?.get('intent'))
  const resultType = params?.get('resultType')
  const resultId = positiveNumber(params?.get('result') ?? null)
  const assessment: AssessmentReference | null = params?.get('intent') === 'assessment' && resultId && (resultType === 'standard' || resultType === 'adaptive')
    ? { type: resultType, id: resultId } : null
  const intent: Intent = assessment ? 'assessment' : action?.intent ?? 'explain'
  return {
    intent, assessment,
    skill: positiveNumber(params?.get('skill') ?? null),
    prompt: assessment ? 'Help me understand this completed result.' : action?.prompt ?? '',
  }
}

interface WorkspaceProps {
  id?: string
  select(id?: string): void
  context: URLSearchParams | null
  status: ReturnType<typeof useRecallaStatus>
  mode: 'full' | 'floating' | 'hidden'
  minimize(): void
  expand(): void
  closeButton: Ref<HTMLButtonElement>
}

export function RecallaWorkspace({ id, select, context, status, mode, minimize, expand, closeButton }: WorkspaceProps) {
  const compact = mode !== 'full'
  const [page, setPage] = useState(1)
  const [historyOpen, setHistoryOpen] = useState(false)
  const [appliedContext, setAppliedContext] = useState(context)
  const [draft, setDraft] = useState(() => promptContext(context).prompt)
  const [draftEdited, setDraftEdited] = useState(false)
  const [intent, setIntent] = useState(() => promptContext(context).intent)
  const [skill, setSkill] = useState(() => promptContext(context).skill)
  if (appliedContext !== context) {
    const next = promptContext(context)
    setAppliedContext(context)
    setIntent(next.intent)
    setSkill(next.skill)
    if (!draftEdited || !draft.trim()) {
      setDraft(next.prompt)
      setDraftEdited(false)
    }
  }
  const [personal, setPersonal] = useState(true)
  const [dialog, setDialog] = useState<'privacy' | 'rename' | 'delete'>()
  const [pending, setPending] = useState(false)
  const [failure, setFailure] = useState('')
  const [failedSubmission, setFailedSubmission] = useState<Submission>()
  const [notice, setNotice] = useState('')
  const [updated, setUpdated] = useState<{ chat: string; rows: Record<string, Turn> }>()
  const [older, setOlder] = useState<{ chat: string; page: number; rows: Turn[]; more: boolean }>()
  const composer = useRef<HTMLTextAreaElement>(null)
  const stream = useRef<HTMLDivElement>(null)
  const busy = useRef(false)
  const activeRequest = useRef<AbortController | null>(null)
  const selectLatest = useRef(select)
  useLayoutEffect(() => { selectLatest.current = select }, [select])
  useEffect(() => () => activeRequest.current?.abort(), [])
  const privacy = useWorkspaceQuery<Privacy>(recallaPath.privacy)
  const chats = useWorkspaceQuery<Page<Conversation>>(recallaPath.chats(page))
  const chat = useWorkspaceQuery<Conversation>(id ? recallaPath.chat(id) : null)
  const messages = useWorkspaceQuery<Page<Turn>>(id ? recallaPath.messages(id) : null)
  const skills = useWorkspaceQuery<TrackedSkill[]>(workspacePath.portfolio({ status: 'all' }), getAllWorkspacePages<TrackedSkill>)
  const olderLoad = useWorkspaceMutation()
  const selectedAssessment = promptContext(appliedContext).assessment
  const assessment = intent === 'assessment' ? selectedAssessment : null
  const olderPage = older?.chat === id ? older : undefined
  const rows = new Map<string, Turn>()
  for (const turn of [...(olderPage?.rows ?? []), ...(messages.data?.results ?? []), ...Object.values(updated?.chat === id ? updated?.rows ?? {} : {})]) {
    rows.set(turn.id, turn)
  }
  const turns = [...rows.values()].sort((a, b) => a.created_at.localeCompare(b.created_at) || a.id.localeCompare(b.id))
  const latest = turns.at(-1)
  const needsPolling = turns.some((turn) => turn.status === 'pending')
  const newest = latest ? latest.id + latest.status + Boolean(latest.reply?.explanation) : ''
  const blocked = !status.data?.enabled || status.data.assessment_active
  const maximum = status.data?.max_input_chars ?? 1600
  const hasGenerative = status.data?.configured_providers.some((provider) =>
    !provider.cooldown && (provider.name === 'ollama' || privacy.data?.cloud_providers.includes(provider.name)),
  )

  useEffect(() => {
    if (!id || !needsPolling || pending) return
    const timer = window.setTimeout(messages.reload, 2100)
    return () => window.clearTimeout(timer)
  }, [id, needsPolling, pending, messages.reload])

  useEffect(() => {
    if (stream.current && newest) stream.current.scrollTop = stream.current.scrollHeight
  }, [newest, id, pending, messages.loading, mode])

  function storeTurn(target: string, turn: Turn) {
    setUpdated((current) => {
      const previous = current?.chat === target ? current.rows : {}
      const next = { ...previous }
      if (turn.status !== 'pending') next[turn.id] = turn
      return { chat: target, rows: next }
    })
  }

  function settle(target: string, turn: Turn) {
    storeTurn(target, turn)
    messages.reload()
    chats.reload()
    chat.reload()
  }

  async function send(submission: Submission) {
    if (busy.current || blocked) return
    busy.current = true
    setPending(true)
    setFailure('')
    setNotice('')
    const controller = new AbortController()
    activeRequest.current = controller
    let target = submission.chat
    try {
      if (!target) {
        const created = await recallaApi.create(controller.signal)
        if (controller.signal.aborted) return
        target = created.id
        selectLatest.current(target)
      }
      const turn = await recallaApi.send(target, submission.message, controller.signal)
      if (controller.signal.aborted) return
      setDraft('')
      setDraftEdited(false)
      setFailedSubmission(undefined)
      settle(target, turn)
    } catch (error) {
      if (controller.signal.aborted) return
      setFailure(describeError(error))
      setFailedSubmission({ ...submission, chat: target })
      if (target) { messages.reload(); chats.reload() }
    } finally {
      if (!controller.signal.aborted) setPending(false)
      activeRequest.current = null
      busy.current = false
    }
  }

  function submit(event?: FormEvent<HTMLFormElement>) {
    event?.preventDefault()
    if (!draft.trim() || blocked || needsPolling || pending) return
    const message: Message = {
      request_id: crypto.randomUUID(), text: draft.trim(), intent,
      personal_context: personal, user_skill: skill, assessment,
    }
    if (failedSubmission && failedSubmission.chat === id) {
      const old = failedSubmission.message
      if (JSON.stringify({ ...old, request_id: message.request_id }) === JSON.stringify(message)) {
        void send(failedSubmission)
        return
      }
    }
    void send({ chat: id, message })
  }

  async function retry(turn: Turn) {
    if (!id || busy.current || blocked) return
    busy.current = true
    setPending(true)
    setFailure('')
    const controller = new AbortController()
    activeRequest.current = controller
    try {
      const result = await recallaApi.retry(id, turn.id, controller.signal)
      if (!controller.signal.aborted) settle(id, result)
    } catch (error) {
      if (!controller.signal.aborted) setFailure(describeError(error))
    } finally {
      if (!controller.signal.aborted) setPending(false)
      activeRequest.current = null
      busy.current = false
    }
  }

  function openConversation(target?: string) {
    setFailure('')
    setNotice('')
    setDraft('')
    setDraftEdited(false)
    setFailedSubmission(undefined)
    setHistoryOpen(false)
    select(target)
    if (!target) requestAnimationFrame(() => composer.current?.focus())
  }

  function loadOlder() {
    if (!id) return
    const next = (olderPage?.page ?? 1) + 1
    void olderLoad.run(() => request<Page<Turn>>(recallaPath.messages(id, next)), (data) =>
      setOlder({ chat: id, page: next, rows: [...(olderPage?.rows ?? []), ...data.results], more: Boolean(data.next) }),
    )
  }

  return <section className={'recalla-shell' + (compact ? ' recalla-compact' : '')} aria-label="Recalla AI">
    <aside className="recalla-history">
      <div className="recalla-history-bar">
        <button className="button secondary compact" onClick={() => openConversation()} disabled={pending}><Plus size={17} /> New conversation</button>
        <button className="button secondary compact recalla-history-toggle" aria-controls="recalla-history-list" aria-expanded={historyOpen} onClick={() => setHistoryOpen(!historyOpen)}>
          History <ChevronDown size={15} />
        </button>
        {compact && latest?.reply && <span className="badge neutral">{latest.reply.mode === 'cloud' ? 'Cloud AI' : latest.reply.mode === 'local' ? 'Local AI' : 'Rule-based guidance'}</span>}
        {compact && !latest?.reply && status.data && !hasGenerative && <span className="badge neutral">Rule-based guidance</span>}
      </div>
      <div className={'recalla-history-list' + (historyOpen ? ' is-open' : '')} id="recalla-history-list">
        <h2>History</h2>
        <QueryView query={chats} label="Loading conversations…">
          {chats.data?.results.length ? <nav aria-label="Conversation history">
            {chats.data.results.map((item) => <button title={item.title} key={item.id} disabled={pending}
              aria-current={item.id === id ? 'page' : undefined} onClick={() => openConversation(item.id)}>
              {item.title}
            </button>)}
          </nav> : <p className="field-hint">Your conversations will appear here.</p>}
          {chats.data && <Pager result={chats.data} page={page} onPage={setPage} />}
        </QueryView>
      </div>
    </aside>

    <div className="recalla-chat">
      <header className="recalla-header">
        <div className="recalla-identity"><span className="recalla-icon"><RecallaMark size={28} /></span>
          <div><h1>Recalla</h1><p>{compact ? 'Recall. Reinforce. Retain.' : 'Intelligence by StillSkilled'}</p></div></div>
        <div className="recalla-header-actions">
          {chat.data && <>
            <button className="icon-button" aria-label="Rename conversation" title="Rename conversation" onClick={() => setDialog('rename')} disabled={pending}><Pencil size={17} /></button>
            <button className="icon-button" aria-label="Delete conversation" title="Delete conversation" onClick={() => setDialog('delete')} disabled={pending}><Trash2 size={17} /></button>
          </>}
          <button className={compact ? 'icon-button' : 'button secondary compact'} aria-label="AI privacy" title="AI privacy" disabled={!privacy.data} onClick={() => setDialog('privacy')}><LockKeyhole size={16} />{!compact && ' AI privacy'}</button>
          {compact && <button type="button" className="icon-button" aria-label="Expand to full-screen" title="Expand to full-screen" onClick={expand}><Maximize2 size={17} /></button>}
          <button type="button" ref={closeButton} className="icon-button" aria-label={compact ? 'Close Recalla' : 'Minimize to floating assistant'} title={compact ? 'Close Recalla' : 'Minimize to floating assistant'} onClick={minimize}>{compact ? <X size={19} /> : <Minimize2 size={17} />}</button>
        </div>
      </header>

      <span className="recalla-sr-only" role="status">{latest?.status === 'ready' ? 'Recalla reply ' + turns.length + ' available. ' + (latest.reply?.mode === 'rules' ? 'Rule-based guidance.' : latest.reply?.mode === 'cloud' ? 'Cloud AI.' : 'Local AI.') : ''}</span>
      <div className="recalla-stream" ref={stream} aria-label="Message history">
        {id ? <QueryView query={messages} label="Loading messages…">
          {chat.data && <h2 className="recalla-thread-title">{chat.data.title}</h2>}
          {(olderPage?.more ?? Boolean(messages.data?.next)) && <button className="button secondary compact" onClick={loadOlder} disabled={olderLoad.pending}>Load older messages</button>}
          <FormError error={olderLoad.error} />
          {turns.map((turn) => <TurnCard key={turn.id} turn={turn} conversation={id} update={(value) => storeTurn(id, value)} retry={(value) => void retry(value)} blocked={blocked || pending} />)}
          {turns.length === 0 && !pending && <p>Send a message to start this conversation.</p>}
        </QueryView> : <div className="recalla-empty">
          <span className="recalla-hero-icon"><RecallaMark size={36} /></span>
          <h2>What will you recall today?</h2>
          {!compact && <p>Recall. Reinforce. Retain.</p>}
          <div className="recalla-suggestions">
            {actions.map(({ intent: action, label, prompt, icon: Icon }) => <button key={action} type="button" disabled={blocked || pending}
              onClick={() => { setIntent(action); setDraft(prompt); setDraftEdited(false); composer.current?.focus() }}>
              <Icon size={18} /> {label}
            </button>)}
          </div>
        </div>}
        {pending && <p className="recalla-wait" role="status">Recalla is preparing your reply…</p>}
      </div>

      <form className="recalla-composer" onSubmit={submit}>
        <QueryView query={status}>
          {status.data?.assessment_active && <p className="recalla-warning" role="status">Recalla pauses tutoring while a standard or adaptive assessment is active. <button type="button" onClick={status.reload}>Check again</button></p>}
          {status.data && !status.data.enabled && <p className="recalla-warning" role="status">Recalla is disabled. You can still view or delete saved conversations.</p>}
        </QueryView>
        <div className="recalla-context">
          <div className="recalla-skill-field"><label htmlFor="recalla-skill">Skill</label><select id="recalla-skill" value={skill ?? ''} onChange={(event) => setSkill(positiveNumber(event.target.value))} disabled={pending || !personal}>
            <option value="">Automatic</option>
            {skills.data?.map((item) => <option key={item.id} value={item.id}>{item.skill.name}</option>)}
          </select></div>
          <label className="recalla-context-toggle"><input type="checkbox" checked={personal} onChange={(event) => setPersonal(event.target.checked)} disabled={pending} /> Personal context</label>
          <div className="recalla-skill-field"><label htmlFor="recalla-focus">Focus</label>
            <select id="recalla-focus" value={intent} disabled={pending} onChange={(event) => setIntent(event.target.value as Intent)}>
              {actions.map((action) => <option key={action.intent} value={action.intent}>{action.label}</option>)}
              {selectedAssessment && <option value="assessment">Assessment explanation</option>}
            </select>
          </div>
        </div>
        <label className="recalla-message-label" htmlFor="recalla-message">Message</label>
        <div className="recalla-input-row">
          <textarea id="recalla-message" ref={composer} value={draft} placeholder="Ask Recalla…" rows={2} maxLength={maximum}
            onChange={(event) => { setDraft(event.target.value); setDraftEdited(true) }} disabled={blocked || pending || needsPolling}
            onKeyDown={(event) => {
              if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') { event.preventDefault(); submit() }
            }} />
          <button type="submit" className="button primary" disabled={!draft.trim() || blocked || pending || needsPolling}><Send size={17} /> Send</button>
        </div>
        <FormError error={failure} />
        {failure && failedSubmission && <button type="button" className="button secondary compact" disabled={blocked || pending} onClick={() => void send(failedSubmission)}>Retry message</button>}
        {notice && <p role="status">{notice}</p>}
        <p className="field-hint">{hasGenerative ? 'AI explanations can be mistaken. ' : compact ? '' : 'Rule-based guidance only. '}Use formal assessments for graded evidence.</p>
      </form>
    </div>

    {mode !== 'hidden' && dialog === 'privacy' && privacy.data && <PrivacyDialog privacy={privacy.data} onClose={() => setDialog(undefined)} onSaved={() => {
      setDialog(undefined); privacy.reload(); status.reload(); setNotice('AI privacy settings saved.')
    }} />}
    {mode !== 'hidden' && dialog === 'rename' && chat.data && <RenameDialog chat={chat.data} close={() => setDialog(undefined)} saved={() => {
      setDialog(undefined); chat.reload(); chats.reload(); setNotice('Conversation renamed.')
    }} />}
    {mode !== 'hidden' && dialog === 'delete' && chat.data && <ConfirmAction title="Delete conversation?" action="Delete conversation" destructive
      onClose={() => setDialog(undefined)} execute={() => recallaApi.remove(chat.data!.id)} onSuccess={() => {
        setDialog(undefined); openConversation(); setPage(1); chats.reload()
      }}>This permanently removes the conversation and its saved messages from StillSkilled.</ConfirmAction>}
  </section>
}
