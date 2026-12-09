import { useEffect, useRef, useState } from 'react'
import { Building2, CalendarClock, ClipboardCheck, Download, Target, Users } from 'lucide-react'
import { Link, useSearchParams } from 'react-router'
import { Empty, Metric, Panel } from '../../components/UI'
import { useWorkspaceQuery } from '../../hooks/useWorkspaceQuery'
import { describeError } from '../../services/apiClient'
import { getAllWorkspacePages } from '../../services/workspaceApi'
import { QueryView } from '../workspace/WorkspaceUI'
import { assignmentStates, dateLabel, exportReport, orgApi, orgUrl, type Assignment, type Coverage, type Organisation, type Outcome, type Requirement, type Summary, type Team } from './api'
import { ErrorBoundaryNotice, Paged, Status } from './ui'

function CoverageBar({ label, numerator, denominator }: { label: string; numerator: number; denominator: number }) {
  return <div className="org-bar"><div><span>{label}</span><strong>{numerator} / {denominator}</strong></div>
    <progress aria-label={label} max={Math.max(1, denominator)} value={numerator} /></div>
}

function CoverageSummary({ coverage }: { coverage: Coverage }) {
  return <div className="org-bars">
    <CoverageBar label="Evidence coverage" numerator={coverage.qualifying} denominator={coverage.pairs} />
    <CoverageBar label="Current threshold attainment" numerator={coverage.statuses.met} denominator={coverage.current_qualifying} />
    <dl className="org-outcomes">{Object.entries(coverage.statuses).map(([status, count]) => <div key={status}><dt><Status value={status} /></dt><dd>{count}</dd></div>)}</dl>
  </div>
}

function teamParam(params: URLSearchParams) {
  const team = params.get('team') ?? ''
  return /^\d+$/.test(team) ? team : ''
}

function TeamSelect({ org, value, change }: { org: Organisation; value: string; change(value: string): void }) {
  const teams = useWorkspaceQuery<Team[]>(orgApi(org.id, 'teams/'), getAllWorkspacePages<Team>)
  return <label>Reporting team<select value={value} onChange={(event) => change(event.target.value)}>
    <option value="">All authorized teams</option>
    {teams.data?.filter((team) => !team.archived_at).map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}
  </select></label>
}

export function Overview({ org, analytics = false }: { org: Organisation; analytics?: boolean }) {
  const [params, setParams] = useSearchParams()
  const team = teamParam(params)
  const query = useWorkspaceQuery<Summary>(orgApi(org.id, (analytics ? 'analytics/' : 'dashboard/') + (team ? '?team=' + team : '')))
  const member = org.role === 'member'
  return <>
    <div className="org-section-title"><div><h2>{analytics ? 'Competency analytics' : member ? 'My overview' : 'Overview'}</h2>
      <p>{analytics ? 'Evidence coverage and observed outcomes across your authorized scope.' : 'Requirements, evidence and learning activity in your workspace.'}</p></div>
      {analytics ? <TeamSelect org={org} value={team} change={(value) => setParams(value ? { team: value } : {})} /> :
        <Link className="button secondary" to={orgUrl(org.id, member ? 'assignments' : 'requirements')}>{member ? 'My assignments' : 'View competencies'}</Link>}
    </div>
    <QueryView query={query} label="Loading competency summary…">{query.data && <Dashboard data={query.data} org={org} member={member} />}</QueryView>
  </>
}

function Dashboard({ data, org, member }: { data: Summary; org: Organisation; member: boolean }) {
  return <>
    <div className="metrics org-metrics">
      {!member && <Metric icon={Users} title="Active members" value={data.active_members} caption="In this scope" />}
      <Metric icon={Building2} title={member ? 'My teams' : 'Active teams'} value={data.teams} caption="In this scope" />
      <Metric icon={Target} title="Competency requirements" value={data.requirements} caption="Active definitions" />
      <Metric icon={ClipboardCheck} title="Learning assignments" value={data.assignments} caption={data.completed_assignments + ' completed'} />
    </div>
    <div className="org-dashboard-grid">
      <Panel title="Assessment evidence" description="One observation per member and applicable requirement.">
        {data.coverage.pairs ? <CoverageSummary coverage={data.coverage} /> : <Empty title="No competency observations yet">Coverage starts when an active member has an applicable requirement.</Empty>}
      </Panel>
      <Panel title="Upcoming reassessments" description="Due within 30 days based on shared qualifying observations.">
        {data.upcoming.length ? <ul className="org-list">{data.upcoming.map((row) => <li key={row.member + ':' + row.requirement}>
          <div><strong>{row.skill}</strong>{!member && <small>{row.member_name}</small>}</div>
          <span className="org-chip"><CalendarClock size={15} />{dateLabel(row.reassess_at)}</span></li>)}</ul>
          : <Empty title="No reassessments due in this view" />}
        {data.upcoming_reassessments > data.upcoming.length && <p className="field-hint">{data.upcoming_reassessments} total upcoming</p>}
      </Panel>
    </div>
    {!member && <Panel title="Team competency coverage" description="Qualifying observations / applicable member–requirement pairs. Counts can overlap when people belong to multiple teams.">
      {data.team_coverage.length ? <div className="org-bars">{data.team_coverage.map((team) => <CoverageBar key={team.id} label={team.name} numerator={team.qualifying} denominator={team.pairs} />)}</div>
        : <Empty title="No teams in this view">{org.role === 'owner' || org.role === 'admin' ? <Link className="text-link" to={orgUrl(org.id, 'teams')}>Manage teams</Link> : null}</Empty>}
    </Panel>}
    {data.review.length > 0 && <Panel title={member ? 'My review priorities' : 'Requirements to review'}>
      <ul className="org-list">{data.review.map((row) => <li key={row.member + ':' + row.requirement}><div>
        <strong>{row.skill}</strong>{!member && <small>{row.member_name}</small>}<small>{row.explanation}</small>
      </div><Status value={row.status} /></li>)}</ul>
    </Panel>}
    {!member && Boolean(data.activity?.length) && <Panel title="Recent workspace activity"><ul className="org-list">
      {data.activity?.map((row, index) => <li key={row.created_at + index}><span>{row.event.replaceAll('_', ' ')}</span><time dateTime={row.created_at}>{dateLabel(row.created_at)}</time></li>)}
    </ul></Panel>}
  </>
}

function CompetencyRows({ rows }: { rows: Outcome[] }) {
  return rows.length ? <div className="table-scroll" tabIndex={0} aria-label="Competency report" role="region"><table className="org-table">
    <thead><tr><th>Member and skill</th><th>Requirement status</th><th>Observed evidence</th></tr></thead>
    <tbody>{rows.map((row) => <tr key={row.member + ':' + row.requirement}>
      <th scope="row">{row.member_name}<small>{row.skill} · Requirement v{row.version}</small></th>
      <td><Status value={row.status} /><small>{row.explanation}</small></td>
      <td>{row.observed_score !== undefined ? <>{row.observed_score}% score · {row.observed_coverage}% coverage<small>{row.assessment} v{row.assessment_version} · {dateLabel(row.observed_at)}</small></> : '—'}</td>
    </tr>)}</tbody>
  </table></div> : <Empty title="No competency observations in this report" />
}

export function Reports({ org }: { org: Organisation }) {
  const [params, setParams] = useSearchParams()
  const team = teamParam(params)
  const member = params.get('member') ?? ''
  const requirement = params.get('requirement') ?? ''
  const kind = params.get('kind') === 'assignments' ? 'assignments' : 'competency'
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  const request = useRef<AbortController | null>(null)
  useEffect(() => () => request.current?.abort(), [])
  const requirements = useWorkspaceQuery<Requirement[]>(orgApi(org.id, 'requirements/'), getAllWorkspacePages<Requirement>)
  function change(key: string, value: string) {
    setParams((prior) => {
      const next = new URLSearchParams(prior)
      if (value) next.set(key, value)
      else next.delete(key)
      return next
    })
  }
  const filter = '?' + new URLSearchParams([...params, ['kind', kind]]).toString()
  async function download() {
    if (request.current) return
    const controller = new AbortController()
    request.current = controller
    setPending(true)
    setError('')
    try { await exportReport(orgApi(org.id, 'reports/export/' + filter), kind, controller.signal) }
    catch (failure) { if (!controller.signal.aborted) setError(describeError(failure)) }
    finally { request.current = null; if (!controller.signal.aborted) setPending(false) }
  }
  return <Panel title="Organisation reports" description="Review the observations and assignments your role can access."
    action={<button className="button secondary" disabled={pending} onClick={() => void download()}><Download size={17} /> Export CSV</button>}>
    <div className="org-filters">
      <label>Report type<select value={kind} onChange={(event) => change('kind', event.target.value)}><option value="competency">Competency summary</option><option value="assignments">Learning assignments</option></select></label>
      <TeamSelect org={org} value={team} change={(value) => change('team', value)} />
      <label>Skill requirement<select value={requirement} onChange={(event) => change('requirement', event.target.value)}><option value="">All requirements</option>
        {requirements.data?.filter((row) => !row.archived_at).map((row) => <option key={row.id} value={row.id}>{row.skill_name} · {row.team_name ?? row.job_role_name ?? 'Entire organisation'}</option>)}</select></label>
      {member && <button className="button secondary compact" onClick={() => change('member', '')}>Clear selected member</button>}
    </div>
    {error && <ErrorBoundaryNotice error={error} />}
    {kind === 'competency' ? <Paged<Outcome> key={kind} path={orgApi(org.id, 'reports/' + filter)}>{(rows) => <CompetencyRows rows={rows} />}</Paged> :
      <Paged<Assignment> key={kind} path={orgApi(org.id, 'reports/' + filter)}>{(rows) => rows.length ? <ul className="org-list">
        {rows.map((row) => <li key={row.id}><div><strong>{row.target}</strong><small>{row.member_name} · Due {dateLabel(row.due_date)}</small></div>
          <span className="org-chip">{assignmentStates[row.state]}</span></li>)}
      </ul> : <Empty title="No assignments in this report" />}</Paged>}
    <p className="field-hint">Evidence coverage includes outdated qualifying observations. Attainment uses current qualifying observations. Small team counts may identify people within an authorized team.</p>
  </Panel>
}
