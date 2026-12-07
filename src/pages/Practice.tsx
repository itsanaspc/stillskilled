import { useState, type FormEvent } from 'react'
import { Activity, Clock3, Plus, Target } from 'lucide-react'
import { Link, useSearchParams } from 'react-router'
import { Dialog, Empty, FormError, PageHeader, Panel, RiskBadge } from '../components/UI'
import { descendingDate, recommendations } from '../features/competency/metrics'
import { useDemo, useDemoAction } from '../hooks/useDemo'
import { dateKey, formatDate } from '../utils/dates'

type Recommendation = ReturnType<typeof recommendations>[number]

function LogForm({ selection, fromExercise, onClose, onSave }: { selection?: Recommendation; fromExercise: boolean; onClose(): void; onSave(): void }) {
  const { state } = useDemo()
  const { run, error, pending } = useDemoAction()
  const [skillId, setSkill] = useState(selection?.skill.id ?? '')
  const [date, setDate] = useState(dateKey)
  const [minutes, setMinutes] = useState(fromExercise ? String(selection?.exercise.minutes ?? '') : '')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const exercise = fromExercise && skillId === selection?.skill.id ? selection.exercise.title : undefined
    if (await run({ type: 'logPractice', practice: { skillId, date, minutes: Number(minutes), exercise } })) onSave()
  }

  return <Dialog title="Log practice" onClose={onClose}><form className="form-stack" onSubmit={submit}>
    {fromExercise && <p>{selection?.exercise.title}</p>}
    <label>Skill<select required value={skillId} onChange={(event) => setSkill(event.target.value)}><option value="">Choose a skill</option>{state.skills.map((skill) => <option value={skill.id} key={skill.id}>{skill.name}</option>)}</select></label>
    <label>Practice date<input type="date" required max={dateKey()} value={date} onChange={(event) => setDate(event.target.value)} /></label>
    <label>Duration in minutes<input type="number" required min={1} max={480} step={1} value={minutes} onChange={(event) => setMinutes(event.target.value)} /></label>
    <p className="field-hint">This session will be recorded as self-reported demo activity.</p>
    <FormError error={error} /><div className="dialog-actions"><button type="button" className="button secondary" onClick={onClose}>Cancel</button><button className="button primary" disabled={pending}>Save session</button></div>
  </form></Dialog>
}

export default function Practice() {
  const { state } = useDemo()
  const [params, setParams] = useSearchParams()
  const [exercise, setExercise] = useState<Recommendation>()
  const [status, setStatus] = useState('')
  const [visible, setVisible] = useState(10)
  const items = recommendations(state)
  const skillFilter = params.get('skill') ?? ''
  const selected = items.find((item) => item.skill.id === skillFilter)
  const shown = selected ? [selected] : items.slice(0, 3)
  const history = state.practice.filter((item) => !selected || item.skillId === selected.skill.id).sort(descendingDate)

  function close() {
    setExercise(undefined)
    const next = new URLSearchParams(params)
    next.delete('log')
    setParams(next, { replace: true })
  }

  function open() {
    const next = new URLSearchParams(params)
    next.set('log', '1')
    setParams(next)
  }

  return <>
    <PageHeader title="Practice Centre" description="Build a regular practice habit with short, skill-specific exercises." action={state.skills.length > 0 && <button className="button primary" onClick={open}><Plus size={18} /> Log practice</button>} />
    {status && <p role="status" className="success-note">{status}</p>}
    <Panel title="Recommended exercises" description={selected ? 'Recommendations for ' + selected.skill.name : 'Today’s priorities, based on the longest practice gaps'} action={
      <select aria-label="Choose skill" value={selected?.skill.id ?? ''} onChange={(event) => { setParams(event.target.value ? { skill: event.target.value } : {}); setVisible(10) }}><option value="">All skills</option>{state.skills.map((skill) => <option value={skill.id} key={skill.id}>{skill.name}</option>)}</select>
    }>
      {shown.length ? <div className="card-grid">{shown.map((item) => <article className="exercise-card" key={item.skill.id}>
        <div className="card-top"><span className="record-icon"><Target size={18} /></span><RiskBadge risk={item.risk} /></div>
        <h3>{item.exercise.title}</h3><p>{item.exercise.description}</p><small>{item.skill.name} · {item.next <= dateKey() ? 'Practice due' : 'Suggested ' + formatDate(item.next, true)}</small>
        <div className="card-bottom"><span><Clock3 size={15} /> {item.exercise.minutes} min</span><button className="button secondary compact" onClick={() => setExercise(item)}>Log exercise</button></div>
      </article>)}</div> : <Empty title="No skills to practise yet"><Link className="text-link" to="/skills">Add a skill</Link></Empty>}
    </Panel>
    <div id="history"><Panel title="Practice history" description="Includes sample sessions and your self-reported logs">
      {history.length ? <><ul className="record-list">{history.slice(0, visible).map((item) => <li key={item.id}><span className="record-icon"><Activity size={17} /></span>
        <div><strong>{item.exercise ?? state.skills.find((skill) => skill.id === item.skillId)?.name}</strong><small>{formatDate(item.date)} · {item.source}</small></div><strong>{item.minutes} min</strong>
      </li>)}</ul>{history.length > visible && <button className="button secondary compact" onClick={() => setVisible(visible + 10)}>Show more sessions</button>}</> : <Empty title="No practice sessions recorded" />}
    </Panel></div>
    {state.skills.length > 0 && (exercise || params.get('log') === '1') && <LogForm selection={exercise ?? selected} fromExercise={Boolean(exercise)} onClose={close} onSave={() => { setStatus('Practice session saved.'); close() }} />}
  </>
}
