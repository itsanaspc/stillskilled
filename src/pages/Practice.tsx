import { useState } from 'react'
import { Activity, CalendarDays, Clock3, Pencil, Plus, Trash2 } from 'lucide-react'
import { Link, useSearchParams } from 'react-router'
import { Empty, Metric, PageHeader, Panel } from '../components/UI'
import { exercises, sampleSkills } from '../data/demo'
import { PracticeDialog } from '../features/practice/PracticeDialog'
import { activityLabels, dateTimeLabel, formatMinutes } from '../features/workspace/display'
import { ConfirmAction, Pager, QueryView } from '../features/workspace/WorkspaceUI'
import { useWorkspaceQuery } from '../hooks/useWorkspaceQuery'
import { getAllWorkspacePages, workspaceApi, workspacePath } from '../services/workspaceApi'
import type { Page, PracticeRecord, PracticeSummary, TrackedSkill } from '../types/workspace'

export default function Practice() {
  const [params, setParams] = useSearchParams()
  const [page, setPage] = useState(1)
  const [editing, setEditing] = useState<PracticeRecord>()
  const [deleting, setDeleting] = useState<PracticeRecord>()
  const [idea, setIdea] = useState<{ skill: string; title: string }>()
  const [status, setStatus] = useState('')
  const filter = { skill: params.get('skill') ?? '', from_date: params.get('from') ?? '', to_date: params.get('to') ?? '' }
  const skills = useWorkspaceQuery<TrackedSkill[]>(workspacePath.portfolio({ status: 'all' }), getAllWorkspacePages<TrackedSkill>)
  const active = skills.data?.filter((skill) => !skill.is_archived) ?? []
  const history = useWorkspaceQuery<Page<PracticeRecord>>(workspacePath.practice({ ...filter, page }))
  const summary = useWorkspaceQuery<PracticeSummary>(workspacePath.practiceStats(filter))
  const stats = summary.data?.practice
  const logging = params.get('log') === '1'
  const ideas = active.flatMap((tracked) => {
    if (tracked.skill.source !== 'system' || (filter.skill && String(tracked.id) !== filter.skill)) return []
    const example = sampleSkills.find((skill) => skill.name.toLowerCase() === tracked.skill.name.toLowerCase())
    return example ? [{ tracked, exercise: exercises[example.id] }] : []
  }).slice(0, 3)

  function setParam(key: string, value: string) {
    setParams((previous) => {
      const next = new URLSearchParams(previous)
      if (value) next.set(key, value)
      else next.delete(key)
      return next
    }, { replace: true })
    if (key !== 'log') setPage(1)
  }

  function saved(message: string) {
    setParam('log', '')
    setIdea(undefined)
    setEditing(undefined)
    setDeleting(undefined)
    setPage(1)
    setStatus(message)
    history.reload()
    summary.reload()
  }

  return <>
    <PageHeader title="Practice Centre" description="Record your sessions and review your actual practice activity."
      action={active.length > 0 ? <button className="button primary" onClick={() => setParam('log', '1')}><Plus size={18} /> Log practice</button>
        : <Link to="/skills" className="button secondary">Manage skills</Link>} />
    {status && <p role="status" className="success-note">{status}</p>}
    <QueryView query={skills}>
      {!active.length && <Panel title="Start practising"><Empty title="No active skills to practise"><Link className="text-link" to="/skills">Add or restore a skill</Link></Empty></Panel>}
    </QueryView>
    {ideas.length > 0 && <Panel title="Exercise ideas" description="Optional starting points for your catalogue skills.">
      <div className="card-grid">{ideas.map(({ tracked, exercise }) => <article className="exercise-card" key={tracked.id}>
        <h3>{exercise.title}</h3><p>{exercise.description}</p><small>{tracked.skill.name}</small>
        <button className="button secondary compact" onClick={() => {
          setIdea({ skill: String(tracked.id), title: exercise.title })
          setParam('log', '1')
        }}>Log exercise</button>
      </article>)}</div>
    </Panel>}
    <QueryView query={summary} label="Loading practice statistics…">
      {stats && <>
        <div className="metrics">
          <Metric icon={Clock3} title="Total practice" value={formatMinutes(stats.total_minutes)} caption="Minutes in this selection" />
          <Metric icon={Activity} title="Practice sessions" value={stats.session_count} caption="Sessions in this selection" tone="blue" />
          <Metric icon={CalendarDays} title="This week" value={formatMinutes(stats.weekly_minutes)} caption={stats.weekly_sessions + ' sessions · UTC week'} tone="amber" />
          <Metric icon={CalendarDays} title="This month" value={formatMinutes(stats.monthly_minutes)} caption="Current UTC calendar month" tone="purple" />
        </div>
        <p className="practice-last">Last practice · {dateTimeLabel(stats.last_practised_at)}{stats.days_since_practice !== null && ' · ' + stats.days_since_practice + ' days since practice'}</p>
      </>}
    </QueryView>
    <div id="history"><Panel title="Practice history" description="Filter your sessions by tracked skill or UTC date range.">
      <div className="table-toolbar practice-filters">
        <label>Skill<select aria-label="Filter practice by skill" value={filter.skill} onChange={(event) => setParam('skill', event.target.value)}>
          <option value="">All tracked skills</option>
          {skills.data?.map((skill) => <option key={skill.id} value={skill.id}>{skill.skill.name}{skill.is_archived ? ' (Archived)' : ''}</option>)}
        </select></label>
        <label>From date<input type="date" value={filter.from_date} onChange={(event) => setParam('from', event.target.value)} /></label>
        <label>To date<input type="date" value={filter.to_date} onChange={(event) => setParam('to', event.target.value)} /></label>
      </div>
      <QueryView query={history}>
        {history.data && (history.data.results.length ? <>
          <ul className="record-list practice-records">{history.data.results.map((record) => <li key={record.id}>
            <span className="record-icon"><Activity size={17} /></span>
            <div><strong>{record.skill_name}</strong><small>{activityLabels[record.activity_type]} · {dateTimeLabel(record.practised_at)}</small>
              {(record.confidence || record.difficulty) && <small>{[record.confidence && 'Confidence ' + record.confidence + '/5', record.difficulty && 'Difficulty ' + record.difficulty + '/5'].filter(Boolean).join(' · ')}</small>}
              {record.notes && <p className="field-hint">{record.notes}</p>}
            </div>
            <strong>{formatMinutes(record.duration_minutes)}</strong>
            <div className="row-actions record-actions">
              <button className="icon-button" aria-label={'Edit practice for ' + record.skill_name} onClick={() => setEditing(record)}><Pencil size={16} /></button>
              <button className="icon-button" aria-label={'Delete practice for ' + record.skill_name} onClick={() => setDeleting(record)}><Trash2 size={16} /></button>
            </div>
          </li>)}</ul>
          <Pager result={history.data} page={page} onPage={setPage} />
        </> : <Empty title="No practice sessions recorded" />)}
      </QueryView>
    </Panel></div>
    {logging && active.length > 0 && <PracticeDialog skills={active} selected={idea?.skill || filter.skill} idea={idea?.title}
      onClose={() => { setIdea(undefined); setParam('log', '') }} onSave={() => saved('Practice session saved.')} />}
    {editing && <PracticeDialog record={editing} skills={active} onClose={() => setEditing(undefined)} onSave={() => saved('Practice session updated.')} />}
    {deleting && <ConfirmAction title="Delete practice session?" action="Delete session" destructive
      execute={() => workspaceApi.deletePractice(deleting.id)} onClose={() => setDeleting(undefined)} onSuccess={() => saved('Practice session deleted.')}>
      This session will be removed and your practice statistics will be updated.
    </ConfirmAction>}
  </>
}
