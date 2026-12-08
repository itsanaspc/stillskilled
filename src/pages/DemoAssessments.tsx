import { useState, type FormEvent } from 'react'
import { CalendarDays, ClipboardCheck, Clock3 } from 'lucide-react'
import { Link, useSearchParams } from 'react-router'
import { DemoNote, Dialog, Empty, FormError, PageHeader, Panel } from '../components/UI'
import { assessments } from '../data/assessments'
import { descendingDate } from '../features/competency/metrics'
import { useDemo, useDemoAction } from '../hooks/useDemo'
import type { Assessment } from '../types/domain'
import { dateKey, formatDate, shiftDate } from '../utils/dates'

const tabs = ['available', 'upcoming', 'completed'] as const

function Schedule({ quiz, onClose, onSave }: { quiz: Assessment; onClose(): void; onSave(): void }) {
  const { state } = useDemo()
  const [date, setDate] = useState(state.scheduled.find((entry) => entry.assessmentId === quiz.id && entry.date >= dateKey())?.date ?? shiftDate(1))
  const { run, error, pending } = useDemoAction()

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (await run({ type: 'scheduleAssessment', id: quiz.id, date })) onSave()
  }

  return <Dialog title="Schedule assessment" onClose={onClose}><form onSubmit={submit} className="form-stack">
    <p>{quiz.title} · About {quiz.minutes} minutes</p>
    <label>Assessment date<input type="date" min={dateKey()} required value={date} onChange={(event) => setDate(event.target.value)} /></label>
    <FormError error={error} /><div className="dialog-actions"><button type="button" className="button secondary" onClick={onClose}>Cancel</button><button className="button primary" disabled={pending}>Save schedule</button></div>
  </form></Dialog>
}

export default function Assessments() {
  const { state } = useDemo()
  const [params, setParams] = useSearchParams()
  const [selected, setSelected] = useState<Assessment>()
  const [visible, setVisible] = useState(10)
  const [status, setStatus] = useState('')
  const tab = tabs.find((item) => item === params.get('tab')) ?? tabs[0]
  const upcoming = [...state.scheduled].sort((a, b) => a.date.localeCompare(b.date)).flatMap((item) => {
    const quiz = assessments.find((entry) => entry.id === item.assessmentId)
    return quiz ? [{ ...item, quiz }] : []
  })
  const completed = [...state.results].sort(descendingDate)

  return <>
    <Link className="text-link" to="/assessments">Back to live assessments</Link>
    <PageHeader title="Demo assessments" description="Explore the browser-local sample quizzes and schedules." />
    <DemoNote>Demo scores appear in the demo passport. Live assessment evidence comes from server-graded attempts.</DemoNote>
    <div className="segmented" aria-label="Assessment views">{tabs.map((item) => <Link key={item} to={item === 'available' ? '/assessments/demo' : '/assessments/demo?tab=' + item} aria-current={tab === item ? 'page' : undefined} onClick={() => setVisible(10)}>{item}</Link>)}</div>
    {status && <p role="status" className="success-note">{status}</p>}
    {tab === 'available' && <div className="card-grid standalone">{assessments.map((quiz) => {
      const tracked = state.skills.find((skill) => skill.id === quiz.skillId)
      return <article className="panel quiz-card" key={quiz.id}>
        <div className="card-top"><span className="record-icon"><ClipboardCheck size={20} /></span><span className="badge neutral">{quiz.difficulty}</span></div>
        <h2>{quiz.title}</h2><p>{tracked?.name ?? 'Skill required'} · {quiz.questions.length} questions</p><small><Clock3 size={15} /> About {quiz.minutes} min</small>
        <div className="card-bottom">{tracked ? <><button className="button secondary compact" onClick={() => setSelected(quiz)}>Schedule</button><Link className="button primary compact" to={'/assessments/demo/' + quiz.id}>Start assessment</Link></> : <Link className="button secondary compact" to="/skills">Manage tracked skills</Link>}</div>
      </article>
    })}</div>}
    {tab === 'upcoming' && <Panel title="Scheduled assessments" description="Past dates stay visible so you can reschedule them">
      {upcoming.length ? <ul className="record-list">{upcoming.map(({ quiz, date }) => <li key={quiz.id}><span className="record-icon"><CalendarDays size={17} /></span><div><Link className="record-title" to={'/assessments/demo/' + quiz.id}>{quiz.title}</Link><small>{formatDate(date)} · {quiz.difficulty} · {quiz.minutes} min{date < dateKey() ? ' · Past due' : ''}</small></div><button className="button secondary compact" onClick={() => setSelected(quiz)}>Reschedule</button></li>)}</ul> : <Empty title="No assessments scheduled"><Link className="text-link" to="/assessments/demo">Find an assessment</Link></Empty>}
    </Panel>}
    {tab === 'completed' && <Panel title="Completed assessments" description="Sample assessment history and your demo attempts">
      {completed.length ? <><ul className="record-list">{completed.slice(0, visible).map((entry) => <li key={entry.id}><span className="record-icon"><ClipboardCheck size={17} /></span><div>
        {entry.answers ? <Link className="record-title" to={'/assessments/demo/' + entry.assessmentId + '?result=' + entry.id}>{entry.title}</Link> : <strong>{entry.title}</strong>}
        <small>{formatDate(entry.date)} · Simulated</small></div><strong>{entry.score}%</strong></li>)}</ul>
        {visible < completed.length && <button className="button secondary compact" onClick={() => setVisible(visible + 10)}>Show more results</button>}</> : <Empty title="No completed assessments" />}
    </Panel>}
    {selected && <Schedule quiz={selected} onClose={() => setSelected(undefined)} onSave={() => { setSelected(undefined); setParams({ tab: 'upcoming' }); setStatus('Assessment scheduled.') }} />}
  </>
}
