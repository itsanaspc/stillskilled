import { useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router'
import { ClipboardCheck, Clock3 } from 'lucide-react'
import { Empty, FormError, PageHeader, Panel } from '../components/UI'
import { AdaptiveCatalogue, AdaptiveHistory } from '../features/assessments/AdaptiveCatalogue'
import { RiskLabel } from '../features/retention/RetentionSummary'
import { Pager, QueryView, useWorkspaceMutation } from '../features/workspace/WorkspaceUI'
import { useWorkspaceQuery } from '../hooks/useWorkspaceQuery'
import { assessmentApi, assessmentPath } from '../services/assessmentApi'
import { retentionPath } from '../services/retentionApi'
import { getAllWorkspacePages, workspacePath } from '../services/workspaceApi'
import type { AssessmentAttempt, AssessmentDefinition, AssessmentSchedule } from '../types/assessment'
import type { Page, TrackedSkill } from '../types/workspace'
import type { RetentionEstimate } from '../types/retention'
import './adaptive-assessment.css'

const modes = ['available', 'history', 'upcoming'] as const

function Available({ initialSkill }: { initialSkill: string }) {
  const [skill, setSkill] = useState(initialSkill)
  const [difficulty, setDifficulty] = useState('')
  const [subject, setSubject] = useState('')
  const [topic, setTopic] = useState('')
  const [page, setPage] = useState(1)
  const query = useWorkspaceQuery<Page<AssessmentDefinition>>(assessmentPath.catalogue({ skill, difficulty, subject, topic, page }))
  const options = useWorkspaceQuery<AssessmentDefinition[]>(assessmentPath.catalogue(), getAllWorkspacePages<AssessmentDefinition>)
  const skills = new Map(options.data?.map((item) => [item.skill_id, item.scope]))
  const subjects = [...new Set(options.data?.map((item) => item.subject).filter(Boolean))].sort()
  const topics = [...new Set(options.data?.filter((item) => !subject || item.subject === subject).flatMap((item) => item.topics))].sort()
  return <Panel title="Available assessments" description="Standard assessments use a preset set of questions for each published form.">
    <div className="table-toolbar">
      <select aria-label="Assessment skill" value={skill} onChange={(event) => { setSkill(event.target.value); setPage(1) }}><option value="">All skills</option>
        {[...skills].map(([id, name]) => <option key={id} value={id}>{name}</option>)}
      </select>
      <select aria-label="Assessment difficulty" value={difficulty} onChange={(event) => { setDifficulty(event.target.value); setPage(1) }}>
        <option value="">All difficulties</option><option value="beginner">Beginner</option><option value="intermediate">Intermediate</option><option value="advanced">Advanced</option>
      </select>
      <select aria-label="Assessment subject" value={subject} onChange={(event) => { setSubject(event.target.value); setTopic(''); setPage(1) }}>
        <option value="">All subjects</option>{subjects.map((name) => <option key={name}>{name}</option>)}
      </select>
      <select aria-label="Assessment topic" value={topic} onChange={(event) => { setTopic(event.target.value); setPage(1) }}>
        <option value="">All topics</option>{topics.map((name) => <option key={name}>{name}</option>)}
      </select>
    </div>
    {options.error && <QueryView query={options}>{null}</QueryView>}
    <QueryView query={query}>
      {query.data?.results.length ? <>
        <div className="card-grid">{query.data.results.map((item) => <article className="quiz-card exercise-card" key={item.id}>
          <div className="card-top"><ClipboardCheck size={19} /><span className="badge neutral priority-label">{item.difficulty}</span></div>
          <h3>{item.title}</h3><p>{item.scope} · {item.question_count} questions</p>
          {item.topics.length > 0 && <p>{item.topics.join(' · ')}</p>}
          <span className="field-hint">{item.user_skill ? 'Available for your tracked skill' : 'Track the catalogue skill to start'}</span>
          <small><Clock3 size={14} /> {item.duration_minutes} min</small>
          <div className="card-bottom"><Link className={'button ' + (item.user_skill ? 'primary' : 'secondary') + ' compact'} to={'/assessments/' + item.id}>View assessment</Link></div>
        </article>)}</div>
        <Pager result={query.data} page={page} onPage={setPage} />
      </> : <Empty title="No published assessments match" />}
    </QueryView>
  </Panel>
}

function Attempts() {
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const query = useWorkspaceQuery<Page<AssessmentAttempt>>(assessmentPath.attempts({ status, page }))
  return <Panel title="Assessment history" action={<select aria-label="Attempt status" value={status} onChange={(event) => { setStatus(event.target.value); setPage(1) }}>
    <option value="">All attempts</option><option value="in_progress">In progress</option><option value="completed">Completed</option><option value="expired">Expired</option>
  </select>}>
    <QueryView query={query}>
      {query.data?.results.length ? <>
        <ul className="record-list">{query.data.results.map((attempt) => <li key={attempt.id}><div>
          <strong>{attempt.assessment.title}</strong>
          <small>{new Date(attempt.started_at).toLocaleString()} · Version {attempt.assessment.version}</small>
        </div>
          {attempt.status === 'completed' ? <Link className="text-link" to={'/assessments/attempts/' + attempt.id + '/result'}>View result</Link>
            : attempt.status === 'in_progress' ? <Link className="text-link" to={'/assessments/attempts/' + attempt.id}>Resume attempt</Link>
              : <span className="badge neutral">Expired</span>}
        </li>)}</ul>
        <Pager result={query.data} page={page} onPage={setPage} />
      </> : <Empty title="No attempts to show" />}
    </QueryView>
  </Panel>
}

function Schedule() {
  const [page, setPage] = useState(1)
  const [track, setTrack] = useState('')
  const [notice, setNotice] = useState('')
  const mutation = useWorkspaceMutation()
  const query = useWorkspaceQuery<Page<AssessmentSchedule>>(assessmentPath.schedule(page))
  const tracks = useWorkspaceQuery<TrackedSkill[]>(workspacePath.portfolio(), getAllWorkspacePages<TrackedSkill>)
  const entries = query.data?.results ?? []
  const preference = useWorkspaceQuery<{ schedule: AssessmentSchedule | null }>(track ? assessmentPath.scheduleDetail(track) : null)
  const retention = useWorkspaceQuery<RetentionEstimate>(track ? retentionPath.detail(track) : null)
  const selected = preference.data?.schedule
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    void mutation.run(() => assessmentApi.schedule(Number(track), Number(fields.get('interval')), fields.has('enabled')), () => {
      setNotice('Reassessment preferences saved.')
      setPage(1)
      query.reload()
      preference.reload()
      retention.reload()
    })
  }
  return <Panel title="Upcoming reassessments" description="Choose a fixed interval for each skill." action={<Link className="text-link" to="/learning">Plan a reassessment</Link>}>
    <QueryView query={tracks}>
      {tracks.data?.length ? <form className="form-stack" onSubmit={submit}>
        <label>Tracked skill<select aria-label="Reassessment skill" required value={track} onChange={(event) => { setTrack(event.target.value); setNotice('') }}>
          <option value="" disabled>Choose a tracked skill</option>
          {tracks.data.map((item) => <option key={item.id} value={item.id}>{item.skill.name}</option>)}
        </select></label>
        <QueryView query={preference}><div key={track + '|' + selected?.interval_days + '|' + selected?.status} className="form-stack">
          <label>Preferred interval<select aria-label="Preferred interval" name="interval" defaultValue={selected?.interval_days ?? 30}>
            {[14, 30, 60, 90].map((days) => <option key={days} value={days}>{days} days</option>)}
          </select></label>
          <label className="switch-row"><span>Enable reassessment</span><input type="checkbox" name="enabled" defaultChecked={selected?.status !== 'disabled'} /></label>
        </div></QueryView>
        <FormError error={mutation.error} />
        {notice && <p role="status" className="success-note">{notice}</p>}
        <button className="button primary" disabled={!track || !preference.data || mutation.pending}>Save schedule</button>
      </form> : <Empty title="Add an active skill to schedule reassessment" />}
    </QueryView>
    <QueryView query={retention} label="Loading retention context…">
      {retention.data && <p><RiskLabel risk={retention.data.risk} /> {retention.data.recommendation?.reason ?? retention.data.risk_reason} Your chosen interval still applies.</p>}
    </QueryView>
    <QueryView query={query}>
      {entries.length ? <>
        <ul className="record-list">{entries.map((item) => <li key={item.user_skill}><div>
          <strong>{item.skill_name}</strong><small>{item.recommended_for ? 'Due ' + item.recommended_for : 'Disabled'} · Every {item.interval_days} days</small>
        </div><Link className="text-link" to={'/assessments?skill=' + item.skill_id}>View options</Link></li>)}</ul>
        {query.data && <Pager result={query.data} page={page} onPage={setPage} />}
      </> : <Empty title="No reassessments scheduled" />}
    </QueryView>
  </Panel>
}

export default function Assessments() {
  const [params] = useSearchParams()
  const tab = modes.find((mode) => mode === params.get('tab')) ?? 'available'
  const initialSkill = params.get('skill') ?? ''
  const adaptive = params.get('mode') === 'adaptive'
  function path(view: string, useAdaptive = adaptive) {
    const query = new URLSearchParams()
    if (view !== 'available') query.set('tab', view)
    if (view !== 'upcoming' && useAdaptive) query.set('mode', 'adaptive')
    if (view === 'available' && initialSkill) query.set('skill', initialSkill)
    return '/assessments' + (query.size ? '?' + query : '')
  }
  return <>
    <PageHeader title="Assessments" description="Take timed, server-graded skill checks and review your results."
      action={<Link className="button secondary" to="/assessments/demo">Demo assessments</Link>} />
    <nav className="segmented" aria-label="Assessment views">{modes.map((mode) => <Link key={mode} to={path(mode)}
      aria-current={tab === mode ? 'page' : undefined}>{mode}</Link>)}</nav>
    {tab !== 'upcoming' && <nav className="segmented" aria-label="Assessment mode">
      <Link to={path(tab, false)} aria-current={!adaptive ? 'page' : undefined}>Standard Assessment</Link>
      <Link to={path(tab, true)} aria-current={adaptive ? 'page' : undefined}>Adaptive Assessment</Link>
    </nav>}
    {tab === 'available' && (adaptive ? <AdaptiveCatalogue key={initialSkill} initialSkill={initialSkill} /> : <Available key={initialSkill} initialSkill={initialSkill} />)}
    {tab === 'history' && (adaptive ? <AdaptiveHistory /> : <Attempts />)}
    {tab === 'upcoming' && <Schedule />}
  </>
}
