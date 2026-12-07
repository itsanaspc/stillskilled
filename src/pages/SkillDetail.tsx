import { useState } from 'react'
import { Activity, CalendarDays, Pencil, Target, Trash2 } from 'lucide-react'
import { Link, useNavigate, useParams } from 'react-router'
import { TrendChart } from '../components/Charts'
import { DemoNote, Empty, Metric, PageHeader, Panel, RiskBadge } from '../components/UI'
import { descendingDate, skillSummary, trend } from '../features/competency/metrics'
import { RemoveSkill, SkillEditor } from '../features/skills/SkillEditor'
import { useDemo } from '../hooks/useDemo'
import { formatDate } from '../utils/dates'

export default function SkillDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { state } = useDemo()
  const [editor, setEditor] = useState(false)
  const [removing, setRemoving] = useState(false)
  const skill = state.skills.find((item) => item.id === id)
  if (!skill) return <><PageHeader title="Skill unavailable" description="The requested skill is no longer in your demo portfolio." /><Link className="button secondary" to="/skills">Return to My Skills</Link></>
  const summary = skillSummary(skill, state)
  const results = state.results.filter((entry) => entry.skillId === id).sort(descendingDate)
  const practice = state.practice.filter((entry) => entry.skillId === id).sort(descendingDate)

  return <>
    <Link className="text-link back-link" to="/skills">My Skills</Link>
    <PageHeader title={skill.name} description={skill.category} action={<><button className="button secondary" onClick={() => setEditor(true)}><Pencil size={16} /> Edit skill</button><Link className="button primary" to={'/practice?skill=' + skill.id + '&log=1'}><Activity size={17} /> Log practice</Link></>} />
    <DemoNote>Estimated refresh risk: <RiskBadge risk={summary.risk} />. The score below comes from simulated assessment evidence.</DemoNote>
    <div className="metrics three">
      <Metric title="Latest assessment" icon={Target} value={summary.result ? summary.result.score + '%' : '—'} caption={summary.result ? formatDate(summary.result.date) : 'No assessment evidence'} />
      <Metric title="Last practice" icon={Activity} value={formatDate(summary.practice?.date, true)} caption={summary.practice ? summary.practice.minutes + ' min logged' : 'No practice logged'} tone="blue" />
      <Metric title="Next recommended practice" icon={CalendarDays} value={formatDate(summary.next, true)} caption={summary.practice ? 'Based on a 14-day interval' : 'Start with a first session'} tone="amber" />
    </div>
    <Panel title="Historical performance" description="Latest demo assessment score at each weekly checkpoint"><TrendChart data={trend(state, 7, [skill])} /></Panel>
    <div className="dashboard-grid lower">
      <Panel title="Assessment history">
        {results.length ? <ul className="record-list">{results.map((entry) => <li key={entry.id}><div><strong>{entry.title}</strong><small>{formatDate(entry.date)} · Simulated</small></div><strong>{entry.score}%</strong></li>)}</ul> : <Empty title="No assessments for this skill"><Link className="text-link" to="/assessments">Browse assessments</Link></Empty>}
      </Panel>
      <Panel title="Practice history">
        {practice.length ? <ul className="record-list">{practice.map((entry) => <li key={entry.id}><div><strong>{entry.exercise ?? 'Practice session'}</strong><small>{formatDate(entry.date)} · {entry.source}</small></div><strong>{entry.minutes} min</strong></li>)}</ul> : <Empty title="No sessions recorded" />}
      </Panel>
    </div>
    <button className="button secondary destructive-text" onClick={() => setRemoving(true)}><Trash2 size={16} /> Remove skill</button>
    {editor && <SkillEditor skill={skill} onClose={() => setEditor(false)} />}
    {removing && <RemoveSkill skill={skill} onClose={() => setRemoving(false)} onRemove={() => navigate('/skills')} />}
  </>
}
