import { useState } from 'react'
import { Link } from 'react-router'
import { Empty, PageHeader, Panel } from '../components/UI'
import { TrendChart } from '../components/Charts'
import { RetentionTrend } from '../features/retention/RetentionDetails'
import { RetentionSummary } from '../features/retention/RetentionSummary'
import { LearningSummary } from '../features/learning/LearningSummary'
import { chartWeeks, formatMinutes } from '../features/workspace/display'
import { QueryView } from '../features/workspace/WorkspaceUI'
import { useWorkspaceQuery } from '../hooks/useWorkspaceQuery'
import { assessmentPath } from '../services/assessmentApi'
import { recallaLink } from '../services/recallaApi'
import { RecallaLink } from '../features/recalla/RecallaContext'
import { adaptivePath, adaptiveStatus, type AdaptiveHistoryRow } from '../services/adaptiveApi'
import type { AssessmentStatistics } from '../types/assessment'
import { getAllWorkspacePages, workspacePath } from '../services/workspaceApi'
import type { Page, PracticeSummary, TrackedSkill } from '../types/workspace'

export default function Analytics() {
  const [skill, setSkill] = useState('')
  const [weeks, setWeeks] = useState(12)
  const portfolio = useWorkspaceQuery<TrackedSkill[]>(workspacePath.portfolio({ status: 'all' }), getAllWorkspacePages<TrackedSkill>)
  const query = useWorkspaceQuery<PracticeSummary>(workspacePath.practiceStats({ skill }))
  const assessment = useWorkspaceQuery<AssessmentStatistics>(assessmentPath.stats(skill))
  const adaptive = useWorkspaceQuery<Page<AdaptiveHistoryRow>>(adaptivePath.history(1, skill))
  const history = query.data?.practice_activity.slice(-weeks) ?? []
  const hasPractice = history.some((period) => period.sessions > 0)
  return <>
    <PageHeader title="Analytics" description="Review practice activity and server-graded assessment results." action={<Link className="button secondary" to="/analytics/demo">Demo analytics</Link>} />
    <RecallaLink className="button secondary" to={recallaLink('progress', skill ? Number(skill) : undefined)}>Understand my progress</RecallaLink>
    <LearningSummary mode="progress" />
    <QueryView query={portfolio}>
      <div className="page-actions">
        <select aria-label="Analytics skill" value={skill} onChange={(event) => setSkill(event.target.value)}>
          <option value="">All tracked skills</option>
          {portfolio.data?.map((item) => <option key={item.id} value={item.id}>{item.skill.name}{item.is_archived && ' (Archived)'}</option>)}
        </select>
        <select aria-label="Analytics period" value={weeks} onChange={(event) => setWeeks(Number(event.target.value))}>
          <option value="4">Last 4 weeks</option><option value="8">Last 8 weeks</option><option value="12">Last 12 weeks</option>
        </select>
      </div>
    </QueryView>
    <Panel title="Assessment performance" description="Most recent 30 graded standard attempts for the selected skills.">
      <QueryView query={assessment}>
        {assessment.data && <>
          <p>{assessment.data.completed} completed · {assessment.data.passed} passed</p>
          {assessment.data.recent.length ? <TrendChart field="score" label="Assessment score" data={[...assessment.data.recent].reverse().map((item) => ({
            date: new Date(item.completed_at).toLocaleDateString(), score: item.percentage,
          }))} /> : <Empty title="No server-graded assessment data" />}
          {assessment.data.by_skill.length > 0 && <div className="table-scroll" tabIndex={0} role="region" aria-label="Assessment performance by skill">
            <table><thead><tr><th>Skill</th><th>Completed</th><th>Average score</th></tr></thead>
            <tbody>{assessment.data.by_skill.map((item) => <tr key={item.user_skill}><td>{item.skill_name}</td><td>{item.completed}</td><td>{item.average}%</td></tr>)}</tbody></table>
          </div>}
        </>}
      </QueryView>
    </Panel>
    <Panel title="Adaptive assessments" description="Review each adaptive attempt against the questions it assigned."
      action={<Link className="text-link" to="/assessments?tab=history&mode=adaptive">Adaptive history</Link>}>
      <QueryView query={adaptive}>
        {adaptive.data?.results.length ? <ul className="record-list">
          {adaptive.data.results.slice(0, 5).map((attempt) => <li key={attempt.id}>
            <div><strong>{attempt.skill_name}</strong><small>{new Date(attempt.started_at).toLocaleDateString()} · {adaptiveStatus[attempt.status]}</small></div>
            <Link className="text-link" to={adaptivePath.run(attempt.id)}>{attempt.status === 'in_progress' ? 'Resume attempt' : 'View result'}</Link>
          </li>)}
        </ul> : <Empty title="No adaptive attempts for the selected skills" />}
      </QueryView>
    </Panel>
    {skill ? <RetentionTrend key={skill} track={skill} /> : <RetentionSummary />}
    <QueryView query={query} label="Loading practice analytics…">
      {query.data && <>
        <div className="two-col">
          <Panel title="Practice duration" description="Total minutes in each UTC week">
            {hasPractice ? <TrendChart data={chartWeeks(history)} field="minutes" label="Minutes practised" percent={false} bars /> : <Empty title="No practice in this period" />}
          </Panel>
          <Panel title="Practice frequency" description="Number of sessions in each UTC week">
            {hasPractice ? <TrendChart data={chartWeeks(history)} field="sessions" label="Practice sessions" percent={false} bars /> : <Empty title="No sessions in this period" />}
          </Panel>
        </div>
        <Panel title="Weekly practice totals">
          <div className="table-scroll" tabIndex={0} role="region" aria-label="Weekly practice totals">
            <table><thead><tr><th>Week of (UTC)</th><th>Duration</th><th>Sessions</th></tr></thead>
              <tbody>{[...history].reverse().map((week) => <tr key={week.week_of}><td>{week.week_of}</td><td>{formatMinutes(week.minutes)}</td><td>{week.sessions}</td></tr>)}</tbody>
            </table>
          </div>
        </Panel>
      </>}
    </QueryView>
  </>
}
