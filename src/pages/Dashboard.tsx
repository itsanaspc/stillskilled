import { useState } from 'react'
import { Activity, CalendarDays, ClipboardCheck, Layers3, Plus, Target } from 'lucide-react'
import { Link } from 'react-router'
import { RiskChart, TrendChart } from '../components/Charts'
import { DemoNote, Empty, Metric, PageHeader, Panel, RiskBadge } from '../components/UI'
import { useDemo } from '../hooks/useDemo'
import { average, descendingDate, recommendations, summaries, trend } from '../features/competency/metrics'
import { assessments } from '../data/assessments'
import { dateKey, formatDate } from '../utils/dates'

export default function Dashboard() {
  const { state } = useDemo()
  const [weeks, setWeeks] = useState(7)
  const skills = summaries(state)
  const score = average(skills.flatMap((item) => item.result ? [item.result.score] : []))
  const practice = [...state.practice].sort(descendingDate).slice(0, 4)
  const upcoming = state.scheduled.filter((item) => item.date >= dateKey()).sort((a, b) => a.date.localeCompare(b.date))
  const refresh = recommendations(state).filter((item) => item.next <= dateKey()).slice(0, 3)

  return <>
    <PageHeader title="Personal overview" description={'Welcome, ' + state.preferences.alias.split(/\s+/)[0] + '. See where your skills stand and what to practise next.'} action={<Link to="/practice?log=1" className="button primary"><Plus size={18} /> Log practice</Link>} />
    <DemoNote>Demo workspace. Assessment scores come from sample history and quiz attempts. Refresh risk is a simulated estimate based on time since practice.</DemoNote>
    <div className="metrics">
      <Metric icon={Layers3} title="Tracked skills" value={skills.length} caption="Across your skill portfolio" />
      <Metric icon={Target} title="Average competency" value={score === null ? '—' : score + '%'} caption="Latest assessment per skill" tone="blue" />
      <Metric icon={Activity} title="Skills needing refresh" value={skills.filter((item) => item.next <= dateKey()).length} caption="Due for practice" tone="amber" />
      <Metric icon={CalendarDays} title="Upcoming assessments" value={upcoming.length} caption={upcoming[0] ? 'Next on ' + formatDate(upcoming[0].date, true) : 'None scheduled'} tone="purple" />
    </div>
    <div className="dashboard-grid">
      <Panel title="Skill retention trend" description="Average latest assessment score by week" action={<select aria-label="Trend period" value={weeks} onChange={(event) => setWeeks(Number(event.target.value))}><option value="4">Last 4 weeks</option><option value="7">Last 7 weeks</option><option value="12">Last 12 weeks</option></select>}>
        <TrendChart data={trend(state, weeks)} />
        <div className="chart-key"><i /> Demonstrated competency · Demo evidence</div>
      </Panel>
      <Panel title="Skill risk distribution" description="Estimated from practice gaps"><RiskChart items={skills} /></Panel>
    </div>
    <div className="dashboard-grid lower">
      <Panel title="Recommended refresh tasks" description="Prioritised by recommended practice date" action={<Link to="/practice" className="text-link">Practice Centre</Link>}>
        {refresh.length ? <ul className="record-list">{refresh.map((item) => <li key={item.skill.id}>
          <span className="record-icon"><Target size={17} /></span><div><Link to={'/practice?skill=' + item.skill.id} className="record-title">{item.exercise.title}</Link><small>{item.skill.name} · {item.exercise.minutes} min</small></div><RiskBadge risk={item.risk} />
        </li>)}</ul> : <Empty title="You’re up to date on refresh tasks" />}
      </Panel>
      <Panel title="Recent practice activity" description="Your latest logged sessions" action={<Link to="/practice#history" className="text-link">View history</Link>}>
        {practice.length ? <ul className="record-list">{practice.map((item) => <li key={item.id}>
          <span className="record-icon"><Activity size={17} /></span><div><strong>{state.skills.find((skill) => skill.id === item.skillId)?.name}</strong><small>{item.minutes} min · {item.source}</small></div><small>{formatDate(item.date, true)}</small>
        </li>)}</ul> : <Empty title="No practice recorded yet"><Link to="/practice?log=1" className="text-link">Log your first session</Link></Empty>}
      </Panel>
    </div>
    <Panel title="Upcoming assessments" action={<Link to="/assessments?tab=upcoming" className="text-link">View schedule</Link>}>
      {upcoming.length ? <ul className="record-list">{upcoming.map((item) => <li key={item.assessmentId}>
        <span className="record-icon"><ClipboardCheck size={17} /></span><div><Link className="record-title" to={'/assessments/' + item.assessmentId}>{assessments.find((quiz) => quiz.id === item.assessmentId)?.title}</Link><small>{formatDate(item.date)}</small></div>
      </li>)}</ul> : <Empty title="No upcoming assessments" />}
    </Panel>
  </>
}
