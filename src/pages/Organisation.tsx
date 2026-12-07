import { useState } from 'react'
import { Activity, Building2, Target, Users } from 'lucide-react'
import { DemoNote, Empty, Metric, PageHeader, Panel } from '../components/UI'
import { teamMatrix } from '../data/demo'
import { average } from '../features/competency/metrics'

const skillNames = ['Python', 'Linux', 'SQL', 'Incident response', 'Git']
const employeeDistribution = [[7, 8, 5, 4, 8], [4, 6, 3, 6, 4], [5, 2, 5, 1, 4], [7, 6, 6, 3, 9]]
const refreshDistribution = [[1, 0, 2, 3, 1], [2, 1, 2, 0, 1], [0, 1, 0, 1, 1], [1, 2, 1, 2, 0]]

export default function Organisation() {
  const [scope, setScope] = useState('')
  const departments = teamMatrix.map((team, index) => ({
    ...team, employees: employeeDistribution[index], refreshes: refreshDistribution[index],
  })).filter((team) => !scope || team.name === scope)
  const people = departments.reduce((sum, team) => sum + team.size, 0)
  const distribution = skillNames.map((name, index) => ({
    name,
    employees: departments.reduce((sum, team) => sum + team.employees[index], 0),
    due: departments.reduce((sum, team) => sum + team.refreshes[index], 0),
  }))
  const score = average(departments.flatMap((team) => team.scores))
  const refresh = [...distribution].filter((item) => item.due > 0).sort((a, b) => b.due - a.due)

  return <>
    <PageHeader title="Organisation dashboard" description="Review sample competency coverage and refresh priorities across departments." action={<span className="badge demo-badge">Prototype preview</span>} />
    <DemoNote>Organisation prototype with fictional departments and simulated aggregate data. There are no employee accounts or live team records.</DemoNote>
    <div className="scope-label"><label htmlFor="department">Department</label><select id="department" value={scope} onChange={(event) => setScope(event.target.value)}><option value="">All departments</option>{teamMatrix.map((team) => <option key={team.name}>{team.name}</option>)}</select></div>
    <div className="metrics">
      <Metric title="Sample employees" icon={Users} value={people} caption="People in selected departments" />
      <Metric title="Departments" icon={Building2} value={departments.length} caption="Included in this view" tone="blue" />
      <Metric title="Average matrix score" icon={Target} value={score === null ? '—' : score + '%'} caption="Unweighted across displayed cells" tone="purple" />
      <Metric title="Refresh assignments" icon={Activity} value={refresh.reduce((sum, item) => sum + item.due, 0)} caption="Counted per employee and skill" tone="amber" />
    </div>
    <Panel title="Team competency matrix" description="Simulated average assessment scores by department and skill">
      <div className="table-scroll" tabIndex={0} role="region" aria-label="Team competency matrix"><table className="heatmap">
        <thead><tr><th>Department</th>{skillNames.map((name) => <th key={name}>{name}</th>)}</tr></thead>
        <tbody>{departments.map((team) => <tr key={team.name}><th scope="row">{team.name}<small>{team.size} employees · {average(team.scores)}% average</small></th>
          {team.scores.map((value, index) => <td key={skillNames[index]}><span className={'heat heat-' + (value >= 85 ? 'high' : value >= 70 ? 'mid' : 'low')}>{value}%</span></td>)}</tr>)}</tbody>
      </table></div>
    </Panel>
    <div className="two-col">
      <Panel title="Employee skill distribution" description="Employees tracking each skill in the sample dataset">
        <div className="comparison-bars">{distribution.map((item) => <div key={item.name}><strong>{item.name}</strong><progress max={people || 1} value={item.employees} aria-label={item.name + ' employee count'} /><span>{item.employees} / {people}</span></div>)}</div>
      </Panel>
      <Panel title="Skills requiring refresh" description="Fictional employee counts by skill">
        {refresh.length ? <ul className="record-list">{refresh.map((item) => <li key={item.name}><div><strong>{item.name}</strong><small>Sample refresh assignments</small></div><span className="badge moderate">{item.due} due</span></li>)}</ul> : <Empty title="No refresh assignments" />}
      </Panel>
    </div>
  </>
}
