import { useState } from 'react'
import { Link } from 'react-router'
import { Empty, PageHeader, Panel } from '../components/UI'
import { EvidencePanel } from '../features/skills/EvidencePanel'
import { AssessmentHistory } from '../features/assessments/AssessmentHistory'
import { RetentionCell } from '../features/retention/RetentionSummary'
import { useRetentionRows } from '../features/retention/useRetentionRows'
import { proficiencyLabel } from '../features/workspace/display'
import { Pager, QueryView } from '../features/workspace/WorkspaceUI'
import { useWorkspaceQuery } from '../hooks/useWorkspaceQuery'
import { workspacePath } from '../services/workspaceApi'
import type { Page, TrackedSkill } from '../types/workspace'

export default function Passport() {
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<TrackedSkill>()
  const portfolio = useWorkspaceQuery<Page<TrackedSkill>>(workspacePath.portfolio({ status: 'all', page }))
  const retention = useRetentionRows(portfolio.data?.results.map((row) => row.id) ?? [])
  return <>
    <PageHeader title="Competency Passport" description="Review your portfolio, personal proficiency ratings and dated evidence." action={<Link className="button secondary" to="/passport/demo">Demo passport and certifications</Link>} />
    <Panel title="Skills portfolio" description="Self-reported levels appear separately from assessment evidence.">
      <QueryView query={portfolio}>
        {portfolio.data && (portfolio.data.results.length ? <>
          <div className="table-scroll" tabIndex={0} role="region" aria-label="Passport skills">
            <table><thead><tr><th>Skill</th><th>Self-reported proficiency</th><th>Assessment evidence</th><th>Experimental retention</th><th>History</th></tr></thead>
              <tbody>{portfolio.data.results.map((tracked) => <tr key={tracked.id}>
                <td><Link className="cell-title" to={'/skills/' + tracked.id}>{tracked.skill.name}</Link><small>{tracked.skill.category.name}{tracked.is_archived && ' · Archived'}</small></td>
                <td>{proficiencyLabel(tracked.proficiency)}</td>
                <td>{tracked.has_assessment_evidence ? 'Available' : 'Not yet assessed'}</td>
                <td className="retention-cell"><RetentionCell row={retention.byTrack.get(tracked.id)} loading={retention.loading} unavailable={Boolean(retention.error)} /></td>
                <td><button className="text-link" aria-label={'Evidence for ' + tracked.skill.name} aria-pressed={selected?.id === tracked.id} onClick={() => setSelected(tracked)}>View evidence</button></td>
              </tr>)}</tbody>
            </table>
          </div>
          <Pager result={portfolio.data} page={page} onPage={(next) => { setPage(next); setSelected(undefined) }} />
        </> : <Empty title="No skills in your portfolio"><Link className="text-link" to="/skills">Add a skill</Link></Empty>)}
      </QueryView>
    </Panel>
    {selected && <><EvidencePanel key={'evidence-' + selected.id} tracked={selected} /><AssessmentHistory key={'assessment-' + selected.id} track={selected.id} /></>}
  </>
}
