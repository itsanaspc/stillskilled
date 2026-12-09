import { ArrowDownRight, ArrowUpRight, BookOpen, Check, ChevronRight, ClipboardCheck, Code2, Ellipsis, Info, Play, Timer } from 'lucide-react'
import { useState, type FormEvent, type ReactNode } from 'react'
import { Link } from 'react-router'
import { Dialog, FormError } from '../../components/UI'
import { useWorkspaceQuery } from '../../hooks/useWorkspaceQuery'
import { mutate } from '../../services/apiClient'
import { workspacePath } from '../../services/workspaceApi'
import type { Page, PracticeRecord } from '../../types/workspace'
import { QueryView, useWorkspaceMutation } from '../workspace/WorkspaceUI'
import { dayLabel, pendingItem } from './LearningSchedule'
import type { LearningItem, Recommendation } from './types'

const feedback = {
  helpful: 'Helpful', not_helpful: 'Not helpful', too_easy: 'Too easy', too_difficult: 'Too difficult',
  already_familiar: 'Already familiar', not_relevant: 'Not relevant', another_format: 'Prefer another format',
}
const categories = {
  initial_assessment: { label: 'Initial assessment', icon: ClipboardCheck, tone: 'violet' },
  reassessment: { label: 'Reassessment', icon: ClipboardCheck, tone: 'violet' },
  practice: { label: 'Practical exercise', icon: Code2, tone: 'green' },
  resource: { label: 'Learning resource', icon: BookOpen, tone: 'blue' },
  foundational: { label: 'Foundational learning', icon: BookOpen, tone: 'blue' },
  review: { label: 'Topic review', icon: BookOpen, tone: 'blue' },
}
const category = (row: Recommendation) => categories[row.type as keyof typeof categories] ?? categories.practice
const actions = { start: 'Start learning', complete: 'Complete activity', skip: 'Skip', replace: 'Replace', reschedule: 'Reschedule', feedback: 'Give feedback' }
export type ActivityAction = keyof typeof actions
export type ActivitySelection = { row: Recommendation; item?: LearningItem; action?: ActivityAction }

const stateLabel = (state: string) => state === 'in_progress' ? 'In progress' : state.charAt(0).toUpperCase() + state.slice(1)

export function ActivityIcon({ row }: { row: Recommendation }) {
  const { icon: Icon, tone } = category(row)
  return <span className={'lp-activity-icon ' + tone}><Icon size={18} aria-hidden="true" /></span>
}

function Status({ item }: { item: LearningItem }) {
  return <span className={'lp-state lp-state-' + item.state}>
    {item.state === 'completed' && <Check size={13} aria-hidden="true" />}
    {item.available || !pendingItem(item) ? stateLabel(item.state) : 'Unavailable'}
  </span>
}

function Overflow({ item, onSelect }: { item: LearningItem; onSelect(selection: ActivitySelection): void }) {
  const extra: ActivityAction[] = []
  if (pendingItem(item)) {
    if (item.available && item.state === 'planned') extra.push('complete')
    extra.push('skip')
    if (item.available) extra.push('reschedule')
    extra.push('replace')
  }
  extra.push('feedback')
  return <details className="lp-overflow"
    onBlur={(event) => { if (!event.currentTarget.contains(event.relatedTarget)) event.currentTarget.open = false }}
    onKeyDown={(event) => {
      if (event.key !== 'Escape' || !event.currentTarget.open) return
      event.preventDefault()
      event.currentTarget.open = false
      event.currentTarget.querySelector('summary')?.focus()
    }}>
    <summary className="icon-button" role="button" aria-label={'More actions for ' + item.recommendation.title}><Ellipsis aria-hidden="true" /></summary>
    <div className="lp-overflow-options">
      {extra.map((action) => <button type="button" key={action} onClick={(event) => {
        const menu = event.currentTarget.closest('details')
        menu?.querySelector('summary')?.focus()
        if (menu) menu.open = false
        onSelect({ row: item.recommendation, item, action })
      }}>{actions[action]}</button>)}
    </div>
  </details>
}

function ActivityControls({ item, onSelect, featured }: {
  item: LearningItem; onSelect(selection: ActivitySelection): void; featured?: boolean;
}) {
  const row = item.recommendation
  const inProgress = item.available && item.state === 'in_progress'
  const canStart = item.available && item.state === 'planned'
  const label = canStart ? 'Start learning' : inProgress ? 'Continue learning' : 'View activity'
  return <div className="lp-row-actions">
    <button className={'button ' + (featured && (canStart || inProgress) ? 'primary' : 'secondary') + ' lp-activity-action'}
      onClick={() => onSelect({ row, item, action: canStart ? 'start' : undefined })}>
      {featured && (canStart || inProgress) && <Play size={15} aria-hidden="true" />}{label}
    </button>
    {inProgress && <button className="lp-text-button" onClick={() => onSelect({ row, item, action: 'complete' })}>Complete</button>}
    <Overflow item={item} onSelect={onSelect} />
  </div>
}

export function FeaturedActivity({ item, onSelect }: { item: LearningItem; onSelect(selection: ActivitySelection): void }) {
  const row = item.recommendation
  return <article className="lp-featured" aria-label="Next planned activity">
    <div className="lp-featured-top"><div className="lp-featured-label"><ActivityIcon row={row} /><p className="lp-kicker">Up next</p></div><Status item={item} /></div>
    <div className="lp-featured-copy">
      <h3>{row.title}</h3>
      <p className="lp-meta lp-featured-meta"><span>{[row.skill, row.topic, category(row).label].filter(Boolean).join(' · ')}</span><span className="lp-duration"><Timer size={15} aria-hidden="true" />{row.minutes} min estimated</span></p>
      <p>{row.description || row.objective || row.instructions}</p>
      {row.reasons[0] && <p className="lp-featured-reason"><ArrowDownRight size={16} aria-hidden="true" />{row.reasons[0]}</p>}
    </div>
    <ActivityControls item={item} onSelect={onSelect} featured />
  </article>
}

export function LearningActivityRow({ item, onSelect }: { item: LearningItem; onSelect(selection: ActivitySelection): void }) {
  const row = item.recommendation
  return <li className="lp-activity-row">
    <ActivityIcon row={row} />
    <div className="lp-row-copy"><h3>{row.title}</h3><p>{[row.skill, row.topic, category(row).label].filter(Boolean).join(' · ')}</p>
      <div className="lp-row-meta"><span>{row.minutes} min estimated</span><Status item={item} /></div>
    </div>
    <ActivityControls item={item} onSelect={onSelect} />
  </li>
}

export function RecommendationRow({ row, scheduled, onSelect }: { row: Recommendation; scheduled?: LearningItem; onSelect(selection: ActivitySelection): void }) {
  return <li className="lp-recommendation">
    <ActivityIcon row={row} />
    <div><h3><button className="lp-link-title" onClick={() => onSelect({ row: scheduled?.recommendation ?? row, item: scheduled })}>
      {row.title}<ChevronRight size={16} aria-hidden="true" />
    </button></h3>
      <p className="lp-recommendation-meta">{[row.skill, row.topic, category(row).label, `${row.minutes} min`].filter(Boolean).join(' · ')}</p>
      {scheduled ? <p className="lp-in-plan"><Check size={14} aria-hidden="true" />In your plan · {dayLabel(scheduled.date)}</p>
        : row.reasons[0] && <p className="lp-recommendation-reason">{row.reasons[0]}</p>}
    </div>
  </li>
}

export function RecommendationMethod() {
  return <details className="lp-method"><summary><Info size={15} aria-hidden="true" /> How suggestions are ranked</summary>
    <p>StillSkilled uses rules based on your goals, schedule, preferences, and workspace activity. Priority reflects planning relevance. Assessment scores and experimental retention estimates remain separate from learning progress.</p>
  </details>
}

function ActivityDetails({ row }: { row: Recommendation }) {
  return <div className="lp-detail-sections">
    {row.description && <p>{row.description}</p>}
    {row.objective && <section><h3>Learning objective</h3><p>{row.objective}</p></section>}
    {row.instructions && <section><h3>Instructions</h3><p>{row.instructions}</p></section>}
    {row.completion && <section><h3>Completion criteria</h3><p>{row.completion}</p></section>}
    {row.url && URL.canParse(row.url) && new URL(row.url).protocol === 'https:' &&
      <a href={row.url} target="_blank" rel="noreferrer noopener" className="button secondary">Open resource{row.provider ? ' at ' + row.provider : ''}<ArrowUpRight size={16} aria-hidden="true" /><span className="sr-only"> (opens in a new tab)</span></a>}
    {row.assessment && <Link className="button secondary" to={'/assessments/' + row.assessment + '?skill=' + row.user_skill}>Open assessment<ArrowUpRight size={16} aria-hidden="true" /></Link>}
    <details className="lp-disclosure"><summary>Why this was recommended</summary>
      <ul>{row.reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul>
      <p>{row.source === 'server_graded_assessment' ? 'Source: graded topic evidence. '
        : row.adaptive_observation ? 'Source: adaptive topic observation. '
          : 'Source: learning planning signals. '}{row.limitations}</p>
      {row.adaptive_observation && <Link className="text-link" to={'/assessments/adaptive/' + row.adaptive_observation.attempt}>View adaptive result</Link>}
      <p>Ranking priority {row.priority}/100. Priority reflects planning relevance.</p>
    </details>
  </div>
}

export function LearningActivityDialog({ selection, onClose, onChanged }: {
  selection: ActivitySelection; onClose(): void; onChanged(message: string): void;
}) {
  const [item, setItem] = useState(selection.item)
  const [action, setAction] = useState(selection.action)
  const [value, setValue] = useState('')
  const [practiceLog, setPracticeLog] = useState('')
  const mutation = useWorkspaceMutation()
  const row = item?.recommendation ?? selection.row
  const logs = useWorkspaceQuery<Page<PracticeRecord>>(action === 'complete'
    ? workspacePath.practice({ skill: row.user_skill, page_size: 30 }) : null)

  function submit(event: FormEvent) {
    event.preventDefault()
    if (!item || !action) return
    const body = action === 'feedback' ? { value } : action === 'reschedule' ? { date: value }
      : action === 'complete' ? { ...(value ? { actual_minutes: Number(value) } : {}), ...(practiceLog ? { practice_log: Number(practiceLog) } : {}) } : {}
    void mutation.run(() => mutate<LearningItem>('me/learning/items/' + item.id + '/' + action + '/', 'POST', body), (result) => {
      setItem(result)
      setAction(undefined)
      setValue('')
      setPracticeLog('')
      onChanged(action === 'feedback' ? 'Feedback saved.' : 'Learning activity updated.')
      if (action !== 'start') onClose()
    })
  }

  const fields: Partial<Record<ActivityAction, ReactNode>> = {
    feedback: <label>Feedback<select required value={value} onChange={(event) => setValue(event.target.value)}><option value="">Choose feedback</option>{Object.entries(feedback).map(([key, label]) => <option value={key} key={key}>{label}</option>)}</select></label>,
    reschedule: <label>New learning date<input required type="date" value={value} onChange={(event) => setValue(event.target.value)} /></label>,
    complete: <><p>Completion is self-reported. Graded assessments remain separate.</p>
      <label>Actual minutes (optional)<input type="number" min="1" max="480" value={value} onChange={(event) => setValue(event.target.value)} /></label>
      <QueryView query={logs} label="Loading recent practice logs…">
        <label>Link a recent practice log (optional)<select value={practiceLog} onChange={(event) => setPracticeLog(event.target.value)}>
          <option value="">No linked practice log</option>
          {logs.data?.results.map((record) => <option value={record.id} key={record.id}>{dayLabel(record.practised_at.slice(0, 10))} · {record.duration_minutes} min · {record.activity_type}</option>)}
        </select></label>
        <p>A linked log contributes its recorded duration once to learning progress.</p>
      </QueryView>
    </>,
    skip: <p>Skip this activity for the selected day.</p>,
    replace: <p>Choose the highest-priority alternative that fits this day.</p>,
  }
  const showDetails = !action || action === 'start'
  return <Dialog title={showDetails ? row.title : actions[action]} onClose={() => { if (!mutation.pending) onClose() }} className="lp-drawer">
    <div className="lp-drawer-body">
      <p className="lp-meta">{[row.skill, row.topic, category(row).label, row.difficulty, `${row.minutes} min estimated`].filter(Boolean).join(' · ')}</p>
      {item && <Status item={item} />}
      {row.due && <p>Reassessment due {dayLabel(row.due)}.</p>}
      {showDetails && <ActivityDetails row={row} />}
      {action && <form id="learning-activity-action" className="lp-form" onSubmit={submit}>{fields[action]}<FormError error={mutation.error} /></form>}
    </div>
    <footer className="lp-drawer-footer">
      <button type="button" className="button secondary" disabled={mutation.pending} onClick={onClose}>{action && !showDetails ? 'Cancel' : 'Close'}</button>
      {action && <button className="button primary" form="learning-activity-action" disabled={mutation.pending}>{mutation.pending ? 'Saving…' : action === 'feedback' ? 'Save feedback' : actions[action]}</button>}
      {!action && item?.available && item.state === 'planned' && <button className="button primary" onClick={() => setAction('start')}>Start learning</button>}
      {!action && item?.available && item.state === 'in_progress' && <button className="button primary" onClick={() => setAction('complete')}>Complete activity</button>}
    </footer>
  </Dialog>
}
