import { BookOpen, CalendarClock, Check, Flag, RotateCcw } from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { Dialog, FormError } from '../../components/UI'
import { useWorkspaceQuery } from '../../hooks/useWorkspaceQuery'
import { mutate } from '../../services/apiClient'
import { getAllWorkspacePages, workspacePath } from '../../services/workspaceApi'
import type { TrackedSkill } from '../../types/workspace'
import { QueryView, useWorkspaceMutation } from '../workspace/WorkspaceUI'
import type { Goal, Preferences } from './types'

const days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
const formats = { reading: 'Reading', video: 'Video tutorials', practice: 'Practical exercises', revision: 'Revision', assessment: 'Assessments' }
const budgets = [15, 30, 45, 60]

function toggle<T>(items: T[], item: T) {
  return items.includes(item) ? items.filter((existing) => existing !== item) : [...items, item]
}

function Chips({ legend, children }: { legend: string; children: ReactNode }) {
  return <fieldset className="lp-chip-field"><legend>{legend}</legend><div className="lp-chips">{children}</div></fieldset>
}

export function LearningPreferences({ query, onClose, onSaved, onFeedbackReset }: {
  query: { data?: Preferences; loading: boolean; error?: string; reload(): void }
  onClose(): void; onSaved(message: string): void; onFeedbackReset(message: string): void;
}) {
  if (!query.data) return <Dialog title="Learning preferences" onClose={onClose} className="lp-drawer">
    <div className="lp-drawer-body"><QueryView query={query} label="Loading learning preferences…">{null}</QueryView></div>
  </Dialog>
  return <PreferenceForm settings={query.data} onClose={onClose} onSaved={onSaved} onFeedbackReset={onFeedbackReset} />
}

function PreferenceForm({ settings, onClose, onSaved, onFeedbackReset }: {
  settings: Preferences; onClose(): void; onSaved(message: string): void; onFeedbackReset(message: string): void;
}) {
  const [form, setForm] = useState(settings)
  const [selected, setSelected] = useState('')
  const [customBudget, setCustomBudget] = useState(!budgets.includes(settings.daily_minutes))
  const [confirmClose, setConfirmClose] = useState(false)
  const [confirmReset, setConfirmReset] = useState(false)
  const [resetMessage, setResetMessage] = useState('')
  const keepEditing = useRef<HTMLButtonElement>(null)
  const customInput = useRef<HTMLInputElement>(null)
  const skills = useWorkspaceQuery<TrackedSkill[]>(workspacePath.portfolio({ status: 'active' }), getAllWorkspacePages<TrackedSkill>)
  const mutation = useWorkspaceMutation()
  const dirty = JSON.stringify(form) !== JSON.stringify(settings)
  const change = <K extends keyof Preferences>(key: K, value: Preferences[K]) => setForm((old) => ({ ...old, [key]: value }))

  useEffect(() => { if (confirmClose) keepEditing.current?.focus() }, [confirmClose])

  function requestClose() {
    if (mutation.pending) return
    if (confirmClose) { setConfirmClose(false); return }
    if (dirty) setConfirmClose(true)
    else onClose()
  }

  function save(event: FormEvent) {
    event.preventDefault()
    const { today: localDate, ...body } = form
    void localDate
    void mutation.run(() => mutate('me/learning/preferences/', 'PATCH', body), () => onSaved('Learning preferences saved.'))
  }

  function goalChange(id: number, update: Partial<Goal>) {
    change('goals', form.goals.map((goal) => goal.user_skill === id ? { ...goal, ...update } : goal))
  }

  return <Dialog title="Learning preferences" onClose={requestClose} className="lp-drawer">
    <div className="lp-drawer-body">
      <p>Make your plan fit your time and goals. Research participation is optional and separate.</p>
      <form id="learning-preferences-form" className="lp-form" onSubmit={save}>
        <section className="lp-form-section">
          <h3><CalendarClock size={18} aria-hidden="true" />Learning schedule</h3>
          <label className="lp-checkbox"><input type="checkbox" checked={form.enabled} onChange={(event) => change('enabled', event.target.checked)} />Enable personalized planning</label>
          <Chips legend="Daily time budget">
            {budgets.map((minutes) => <button className="lp-chip" type="button" key={minutes}
              aria-pressed={!customBudget && form.daily_minutes === minutes}
              onClick={() => { setCustomBudget(false); change('daily_minutes', minutes) }}>{minutes} min</button>)}
            <button className="lp-chip" type="button" aria-pressed={customBudget} onClick={() => {
              setCustomBudget(true)
              requestAnimationFrame(() => customInput.current?.focus())
            }}>Custom</button>
          </Chips>
          {customBudget && <label>Daily minutes<input ref={customInput} type="number" min="5" max="240" required value={form.daily_minutes || ''} onChange={(event) => change('daily_minutes', event.target.valueAsNumber)} /></label>}
          <div className="lp-form-grid">
            <label>Preferred practice minutes<input type="number" min="5" max="120" required value={form.practice_minutes || ''} onChange={(event) => change('practice_minutes', event.target.valueAsNumber)} /></label>
            <label>Maximum activities per day<input type="number" min="1" max="8" required value={form.max_activities || ''} onChange={(event) => change('max_activities', event.target.valueAsNumber)} /></label>
          </div>
          <label>Timezone<input required maxLength={64} value={form.timezone} placeholder="Asia/Kolkata" onChange={(event) => change('timezone', event.target.value)} /></label>
          <Chips legend="Learning days">{days.map((day, index) => <label className="lp-chip lp-choice" key={day}>
            <input type="checkbox" aria-label={day} checked={form.days.includes(index)} onChange={() => change('days', toggle(form.days, index))} />
            {day.slice(0, 3)}
          </label>)}</Chips>
          {!form.days.length && <p role="alert">Choose at least one learning day.</p>}
        </section>
        <section className="lp-form-section">
          <h3><BookOpen size={18} aria-hidden="true" />Learning preferences</h3>
          <label>Preferred difficulty<select value={form.difficulty} onChange={(event) => change('difficulty', event.target.value)}><option value="">Any</option><option value="beginner">Beginner</option><option value="intermediate">Intermediate</option><option value="advanced">Advanced</option></select></label>
          <Chips legend="Preferred formats">{Object.entries(formats).map(([value, label]) => <label className="lp-chip lp-choice" key={value}>
            <input type="checkbox" checked={form.formats.includes(value)} onChange={() => change('formats', toggle(form.formats, value))} />{label}
          </label>)}</Chips>
        </section>
        <section className="lp-form-section">
          <h3><Flag size={18} aria-hidden="true" />Learning goals</h3>
          <QueryView query={skills} label="Loading target skills…">
            <div className="lp-goal-picker"><label>Target skill<select value={selected} onChange={(event) => setSelected(event.target.value)}><option value="">Choose a tracked skill</option>
              {skills.data?.filter((skill) => !form.goals.some((goal) => goal.user_skill === skill.id)).map((skill) => <option key={skill.id} value={skill.id}>{skill.skill.name}</option>)}
            </select></label>
              <button type="button" className="button secondary" disabled={!selected || form.goals.length >= 50} onClick={() => {
                change('goals', [...form.goals, { user_skill: Number(selected), objective: '', target_date: null }]); setSelected('')
              }}>Add goal</button></div>
            {form.goals.map((goal) => <div className="lp-goal" key={goal.user_skill}>
              <div><strong>{skills.data?.find((record) => record.id === goal.user_skill)?.skill.name ?? 'Tracked skill'}</strong>
                <button type="button" className="lp-text-button" onClick={() => change('goals', form.goals.filter((row) => row.user_skill !== goal.user_skill))}>Remove goal</button></div>
              <label>Learning objective<input value={goal.objective} maxLength={500} onChange={(event) => goalChange(goal.user_skill, { objective: event.target.value })} /></label>
              <label>Optional target date<input type="date" value={goal.target_date ?? ''} onChange={(event) => goalChange(goal.user_skill, { target_date: event.target.value || null })} /></label>
            </div>)}
          </QueryView>
        </section>
        <section className="lp-form-section">
          <h3><RotateCcw size={18} aria-hidden="true" />Feedback settings</h3>
          <p>Reset how past feedback affects future suggestions. Your feedback history stays available.</p>
          {confirmReset ? <div className="lp-inline-actions">
            <button type="button" className="button secondary" disabled={mutation.pending} onClick={() => setConfirmReset(false)}>Keep feedback influence</button>
            <button type="button" className="button secondary" disabled={mutation.pending} onClick={() => void mutation.run(
              () => mutate('me/learning/feedback/reset/', 'POST', {}), () => {
                const message = 'Feedback influence reset.'
                setResetMessage(message); setConfirmReset(false); onFeedbackReset(message)
              },
            )}>Confirm reset</button>
          </div> : <button type="button" className="button secondary lp-fit" disabled={mutation.pending} onClick={() => setConfirmReset(true)}>Reset feedback influence</button>}
          {resetMessage && <p role="status"><Check size={15} aria-hidden="true" /> {resetMessage}</p>}
        </section>
        <FormError error={mutation.error} />
      </form>
    </div>
    <footer className="lp-drawer-footer">
      {confirmClose ? <><p role="alert">Discard your unsaved preferences?</p>
        <button ref={keepEditing} className="button secondary" type="button" onClick={() => setConfirmClose(false)}>Keep editing</button>
        <button className="button primary" type="button" onClick={onClose}>Discard changes</button></>
        : <><button className="button secondary" type="button" disabled={mutation.pending} onClick={requestClose}>Cancel</button>
          <button className="button primary" form="learning-preferences-form" disabled={mutation.pending || !form.days.length}>{mutation.pending ? 'Saving…' : 'Save preferences'}</button></>}
    </footer>
  </Dialog>
}
