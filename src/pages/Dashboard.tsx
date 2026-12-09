import { Activity, Archive, Clock3, Layers3, Plus } from 'lucide-react'
import { Link } from 'react-router'
import { TrendChart } from '../components/Charts'
import { Empty, Metric, PageHeader, Panel } from '../components/UI'
import { ResultList } from '../features/assessments/AssessmentHistory'
import { RetentionSummary } from '../features/retention/RetentionSummary'
import { LearningSummary } from '../features/learning/LearningSummary'
import { chartWeeks, dateTimeLabel, formatMinutes, proficiencyLabel } from '../features/workspace/display'
import { QueryView } from '../features/workspace/WorkspaceUI'
import { useAuth } from '../hooks/useAuth'
import { useWorkspaceQuery } from '../hooks/useWorkspaceQuery'
import { workspacePath } from '../services/workspaceApi'
import { recallaLink } from '../services/recallaApi'
import { RecallaLink } from '../features/recalla/RecallaContext'
import type { WorkspaceDashboard } from '../types/workspace'

export default function Dashboard() {
  const { state } = useAuth()
  const query = useWorkspaceQuery<WorkspaceDashboard>(workspacePath.dashboard)
  const summary = query.data
  const name = state.status === 'authenticated' ? state.user.first_name : ''
  return <>
    <PageHeader title="Personal overview" description={(name ? 'Welcome, ' + name + '. ' : '') + 'Review your tracked skills and recorded practice.'}
      action={summary && (summary.active_count
        ? <Link to="/practice?log=1" className="button primary"><Plus size={18} /> Log practice</Link>
        : <Link to="/skills" className="button primary"><Plus size={18} /> Add a skill</Link>)} />
    <QueryView query={query} label="Loading your workspace…">
      {summary && <>
        <div className="metrics">
          <Metric icon={Layers3} title="Active tracked skills" value={summary.active_count} caption="In your current portfolio" />
          <Metric icon={Archive} title="Archived skills" value={summary.archived_count} caption="Practice history is retained" tone="blue" />
          <Metric icon={Clock3} title="Total practice duration" value={formatMinutes(summary.practice.total_minutes)} caption="Across all tracked skills" tone="amber" />
          <Metric icon={Activity} title="Practice sessions this week" value={summary.practice.weekly_sessions} caption="Since Monday · UTC" tone="purple" />
        </div>
        <RecallaLink className="button secondary" to={recallaLink('review')}>Ask Recalla what to review</RecallaLink>
        <RetentionSummary />
        <LearningSummary mode="overview" />
        <div className="dashboard-grid">
          <Panel title="Practice activity" description="Minutes logged per week · Last 12 weeks">
            {summary.practice_activity.some((period) => period.minutes) ? <TrendChart data={chartWeeks(summary.practice_activity)} field="minutes" label="Minutes practised" percent={false} bars />
              : <Empty title="No practice in the last 12 weeks"><Link className="text-link" to="/practice">Open Practice Centre</Link></Empty>}
          </Panel>
          <Panel title="Self-reported proficiency" description="Current levels across active tracked skills">
            {summary.active_count ? <ul className="record-list">{summary.proficiency_distribution.map(({ level, count }) => <li key={level ?? 'none'}><div>{proficiencyLabel(level)}</div><strong>{count}</strong></li>)}</ul>
              : <Empty title="No active skills to summarise" />}
          </Panel>
        </div>
        <div className="dashboard-grid lower">
          <Panel title="Recently practised skills" action={<Link className="text-link" to="/practice#history">View history</Link>}>
            {summary.recent_skills.length ? <ul className="record-list">{summary.recent_skills.map((skill) => <li key={skill.id}><div>
              <Link className="record-title" to={'/skills/' + skill.id}>{skill.name}</Link>
              <small>{dateTimeLabel(skill.last_practised_at)}{skill.is_archived && ' · Archived'}</small>
            </div></li>)}</ul> : <Empty title="No practice sessions recorded" />}
          </Panel>
          <Panel title="Skills with no recorded practice" description={summary.no_practice_count + ' active skills in this list'} action={<Link className="text-link" to="/skills">Open My Skills</Link>}>
            {summary.no_practice_skills.length ? <ul className="record-list">{summary.no_practice_skills.map((skill) => <li key={skill.id}><div>
              <Link className="record-title" to={'/practice?skill=' + skill.id + '&log=1'}>{skill.skill__name}</Link>
            </div></li>)}</ul> : <Empty title="No unpractised active skills" />}
          </Panel>
        </div>
        <div className="dashboard-grid lower">
          <Panel title="Demonstrated competency" description={summary.assessments.completed_count + ' completed assessments · ' + summary.assessments.not_assessed_count + ' active skills not yet assessed'}
            action={<Link className="text-link" to="/assessments?tab=history">Assessment history</Link>}>
            {summary.assessments.completed_count ? <ResultList results={summary.assessments.recent_results} />
              : <Empty title="Not yet assessed"><Link className="text-link" to="/assessments">Browse assessments</Link></Empty>}
          </Panel>
          <Panel title="Upcoming reassessments" action={<Link className="text-link" to="/assessments?tab=upcoming">Manage schedule</Link>}>
            {summary.assessments.upcoming.length ? <ul className="record-list">{summary.assessments.upcoming.map((entry) => <li key={entry.user_skill}><div>
              <Link className="record-title" to={'/assessments?skill=' + entry.skill_id}>{entry.skill_name}</Link>
              <small>Due {entry.recommended_for} · Every {entry.interval_days} days</small>
            </div></li>)}</ul> : <Empty title="No reassessments scheduled" />}
          </Panel>
        </div>
      </>}
    </QueryView>
  </>
}
