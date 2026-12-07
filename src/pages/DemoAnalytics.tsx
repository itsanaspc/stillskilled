import { useState } from 'react'
import { Link } from 'react-router'
import { Empty, DemoNote, PageHeader, Panel } from '../components/UI'
import { RiskChart, TrendChart } from '../components/Charts'
import { skillSummary, summaries, trend } from '../features/competency/metrics'
import { useDemo } from '../hooks/useDemo'

export default function DemoAnalytics() {
  const { state } = useDemo()
  const [weeks, setWeeks] = useState(7)
  const [comparison, setComparison] = useState('')
  const [against, setAgainst] = useState('')
  const [scope, setScope] = useState('')
  const skills = state.skills
  const selected = skills.find((skill) => skill.id === scope)
  const displayed = selected ? [selected] : skills
  const data = trend(state, weeks, displayed)
  const all = summaries(state)
  const first = skills.find((skill) => skill.id === comparison) ?? skills[0]
  const second = skills.find((skill) => skill.id === against) ?? skills.find((skill) => skill.id !== first?.id)

  return <>
    <Link className="text-link" to="/analytics">Back to practice analytics</Link>
    <PageHeader title="Demo analytics" description="Explore examples of assessment charts and sample practice activity." action={
      <><select aria-label="Analytics skill" value={scope} onChange={(event) => setScope(event.target.value)}><option value="">All skills</option>{skills.map((skill) => <option key={skill.id} value={skill.id}>{skill.name}</option>)}</select>
        <select aria-label="Analytics period" value={weeks} onChange={(event) => setWeeks(Number(event.target.value))}><option value="4">Last 4 weeks</option><option value="7">Last 7 weeks</option><option value="12">Last 12 weeks</option></select></>
    } />
    <DemoNote>This preview uses browser-local example data and demo quiz attempts. Chart values and risk estimates are simulated.</DemoNote>
    <div className="dashboard-grid">
      <Panel title="Competency trend" description="Average latest assessment score"><TrendChart data={data} /></Panel>
      <Panel title="Skill risk distribution" description="Current practice-based estimates"><RiskChart items={selected ? all.filter((item) => item.skill.id === selected.id) : all} /></Panel>
    </div>
    <div className="two-col">
      <Panel title="Practice frequency" description="Logged sessions per week"><TrendChart data={data} field="sessions" label="Sessions" percent={false} bars /></Panel>
      <Panel title="Assessment performance" description="Average score of attempts per week"><TrendChart data={data} field="assessments" label="Average attempt score" bars /></Panel>
    </div>
    <Panel title="Skill comparison" description="Latest demonstrated scores for two tracked skills">
      {first && second ? <><div className="comparison-selects">
        <label>First skill<select value={first.id} onChange={(event) => { setComparison(event.target.value); if (event.target.value === second.id) setAgainst(first.id) }}>{skills.map((skill) => <option key={skill.id} value={skill.id}>{skill.name}</option>)}</select></label>
        <label>Second skill<select value={second.id} onChange={(event) => setAgainst(event.target.value)}>{skills.filter((skill) => skill.id !== first.id).map((skill) => <option key={skill.id} value={skill.id}>{skill.name}</option>)}</select></label>
      </div><div className="comparison-bars">{[first, second].map((skill) => {
        const score = skillSummary(skill, state).result?.score
        return <div key={skill.id}><strong>{skill.name}</strong>{score === undefined ? <span>No evidence</span> : <><progress max={100} value={score} aria-label={skill.name + ' score'} /><span>{score}%</span></>}</div>
      })}</div></> : <Empty title="Track at least two skills to compare them" />}
    </Panel>
    <Panel title="Competency heatmap" description="Latest demo assessment score at each weekly checkpoint">
      {displayed.length ? <div className="table-scroll" tabIndex={0} role="region" aria-label="Competency heatmap"><table className="heatmap">
        <thead><tr><th>Skill</th>{data.map((point) => <th key={point.end}>{point.date}</th>)}</tr></thead>
        <tbody>{displayed.map((skill) => <tr key={skill.id}><th scope="row">{skill.name}</th>{data.map((point) => {
          const score = skillSummary(skill, state, point.end).result?.score
          return <td key={point.end}><span className={score === undefined ? 'heat empty-cell' : 'heat heat-' + (score >= 85 ? 'high' : score >= 70 ? 'mid' : 'low')}>{score === undefined ? '—' : score + '%'}</span></td>
        })}</tr>)}</tbody>
      </table></div> : <Empty title="No tracked skills to display" />}
    </Panel>
  </>
}
