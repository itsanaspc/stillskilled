import { useState } from 'react'
import { Link } from 'react-router'
import { History, LockKeyhole, Plus } from 'lucide-react'
import { Dialog, Empty, Panel } from '../../components/UI'
import { useWorkspaceQuery } from '../../hooks/useWorkspaceQuery'
import { getAllWorkspacePages, workspaceApi, workspacePath } from '../../services/workspaceApi'
import type { CatalogueSkill, Page } from '../../types/workspace'
import { useWorkspaceMutation } from '../workspace/WorkspaceUI'
import { assignmentStates, dateLabel, isAdmin, orgApi, orgUrl, type AssessmentEvidence, type Assignment, type Member, type Named, type Options, type Organisation, type Requirement, type RequirementVersion, type Team } from './api'
import { Editor, ErrorBoundaryNotice, Paged, Status, id, strings, text } from './ui'

type Props = { org: Organisation; changed(): void }
const difficulties = ['beginner', 'intermediate', 'advanced']
const priorities = ['essential', 'important', 'development']
const assignmentKinds = {
  review: 'Review a skill', assessment: 'Complete a published assessment', practice: 'Complete a reviewed activity',
  resource: 'Review a learning resource', reassess: 'Reassess a skill',
}

function RequirementEditor({ org, row, close, changed }: Props & { row?: Requirement; close(): void }) {
  const [search, setSearch] = useState('')
  const [skill, setSkill] = useState(row?.skill ?? 0)
  const [selectedSkill, setSelectedSkill] = useState(row?.skill_name ?? '')
  const [scope, setScope] = useState(org.role === 'manager' ? 'team' : 'organisation')
  const catalogue = useWorkspaceQuery<Page<CatalogueSkill>>(row ? null : workspacePath.catalogue({ source: 'system', q: search, page_size: 30 }))
  const teams = useWorkspaceQuery<Team[]>(orgApi(org.id, 'teams/'), getAllWorkspacePages<Team>)
  const jobs = useWorkspaceQuery<Named[]>(isAdmin(org.role) ? orgApi(org.id, 'job-roles/') : null, getAllWorkspacePages<Named>)
  const options = useWorkspaceQuery<Options>(skill ? orgApi(org.id, 'catalogue-options/?skill=' + skill) : null)
  const current = row?.current
  return <Editor wide title={row ? 'Publish requirement revision' : 'Define a competency'} action={row ? 'Publish version' : 'Create requirement'} close={close}
    path={orgApi(org.id, 'requirements/' + (row ? row.id + '/' : ''))} method={row ? 'PATCH' : 'POST'} saved={changed}
    read={(data) => ({
      ...(!row ? { skill, team: id(data, 'team'), job_role: id(data, 'job_role') } : {}),
      ...strings(data, 'difficulty', 'priority'),
      topics: text(data, 'topics').split(',').map((value) => value.trim()).filter(Boolean),
      minimum_score: Number(text(data, 'minimum_score')), minimum_coverage: Number(text(data, 'minimum_coverage')),
      maximum_age_days: Number(text(data, 'maximum_age_days')), reassess_days: Number(text(data, 'reassess_days')),
      target_date: text(data, 'target_date') || null,
    })}
    fields={<>
      {row ? <p>{row.skill_name} · Revision of version {row.current.number}</p> : <>
        <div className="org-form-grid"><label>Search skill catalogue<input value={search} onChange={(event) => setSearch(event.target.value)} maxLength={100} /></label>
          <label>Required skill<select value={skill || ''} required onChange={(event) => {
            setSkill(Number(event.target.value))
            setSelectedSkill(event.target.selectedOptions[0]?.textContent ?? '')
          }}><option value="">Select a catalogue skill</option>
            {skill > 0 && !catalogue.data?.results.some((item) => item.id === skill) && <option value={skill}>{selectedSkill}</option>}
            {catalogue.data?.results.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select></label></div>
        <div className="org-form-grid"><label>Applies to<select value={scope} onChange={(event) => setScope(event.target.value)}>
          {isAdmin(org.role) && <option value="organisation">Entire organisation</option>}<option value="team">One team</option>
          {isAdmin(org.role) && <option value="job">One job role</option>}
        </select></label>
          {scope === 'team' && <label>Team<select required name="team" defaultValue=""><option value="">Select a team</option>{teams.data?.filter((row) => !row.archived_at).map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}</select></label>}
          {scope === 'job' && <label>Job role<select required name="job_role" defaultValue=""><option value="">Select a job role</option>{jobs.data?.filter((row) => !row.archived_at).map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}</select></label>}
        </div>
      </>}
      <label>Required topics<input name="topics" maxLength={1200} defaultValue={current?.topics.join(', ')} placeholder="Leave blank for the whole form" /></label>
      {options.data && options.data.topics.length > 0 && <p className="field-hint">Separate topics with commas. Available topics include {options.data.topics.join(', ')}.</p>}
      <div className="org-form-grid">
        <label>Assessment difficulty<select name="difficulty" defaultValue={current?.difficulty ?? 'beginner'}>{difficulties.map((value) => <option key={value}>{value}</option>)}</select></label>
        <label>Priority<select name="priority" defaultValue={current?.priority ?? 'important'}>{priorities.map((value) => <option key={value}>{value}</option>)}</select></label>
        <label>Minimum observed score (%)<input name="minimum_score" type="number" min={1} max={100} defaultValue={current?.minimum_score ?? 70} required /></label>
        <label>Minimum coverage (%)<input name="minimum_coverage" type="number" min={1} max={100} defaultValue={current?.minimum_coverage ?? 100} required /></label>
        <label>Maximum evidence age (days)<input name="maximum_age_days" type="number" min={1} max={3650} defaultValue={current?.maximum_age_days ?? 90} required /></label>
        <label>Reassess after (days)<input name="reassess_days" type="number" min={1} max={3650} defaultValue={current?.reassess_days ?? 60} required /></label>
        <label>Target date<input type="date" name="target_date" defaultValue={current?.target_date ?? ''} /></label>
      </div>
    </>} />
}

export function Requirements({ org, changed }: Props) {
  const [editing, setEditing] = useState<Requirement | 'new'>()
  const [history, setHistory] = useState<Requirement>()
  const [archive, setArchive] = useState<Requirement>()
  const [notice, setNotice] = useState('')
  const track = useWorkspaceMutation()
  const canDefine = isAdmin(org.role) || (org.role === 'manager' && org.manager_requirements)
  return <Panel title="Competency requirements" description="Thresholds use shared, observed standard-assessment evidence."
    action={canDefine && <button className="button primary" onClick={() => setEditing('new')}><Plus size={17} /> Define competency</button>}>
    <p className="org-note">A score meeting a threshold describes the assessment observation. Professional competency requires broader evidence.</p>
    {track.error && <ErrorBoundaryNotice error={track.error} />}{notice && <p role="status">{notice}</p>}
    <Paged<Requirement> path={orgApi(org.id, 'requirements/')}>{(rows) => rows.length ? <ul className="org-list">
      {rows.map((row) => <li key={row.id}><div><strong>{row.skill_name}</strong>
        <small>{row.team_name ?? row.job_role_name ?? 'Entire organisation'} · {row.current.difficulty} · Version {row.current.number}</small>
        <small>{row.current.minimum_score}% score · {row.current.minimum_coverage}% coverage · {row.current.maximum_age_days} days maximum evidence age</small>
        {row.current.topics.length > 0 && <small>Topics · {row.current.topics.join(', ')}</small>}
      </div><div className="org-actions">
        {row.archived_at ? <Status value="archived" /> : <>
          <button className="button secondary compact" disabled={track.pending} onClick={() => void track.run(() => workspaceApi.addSkill(row.skill), () => setNotice(row.skill_name + ' was added to your personal skills.'))}>Track personally</button>
          {isAdmin(org.role) && <Link className="button secondary compact" to={orgUrl(org.id, 'reports') + '?requirement=' + row.id}>Report</Link>}
          {(isAdmin(org.role) || (canDefine && row.team)) && <>
            <button className="button secondary compact" onClick={() => setEditing(row)}>Revise</button>
            <button className="button secondary compact" onClick={() => setArchive(row)}>Archive</button>
          </>}
        </>}
        <button className="button secondary compact" onClick={() => setHistory(row)}><History size={15} /> History</button>
      </div></li>)}</ul> : <Empty title="No competency requirements in this scope" />}</Paged>
    {editing && <RequirementEditor org={org} row={editing === 'new' ? undefined : editing} close={() => setEditing(undefined)} changed={changed} />}
    {history && <Dialog title={history.skill_name + ' requirement history'} onClose={() => setHistory(undefined)}>
      <Paged<RequirementVersion> path={orgApi(org.id, 'requirements/' + history.id + '/versions/')}>{(rows) => <ul className="org-list">{rows.map((row) => <li key={row.number}><div><strong>Version {row.number}</strong>
        <small>{dateLabel(row.created_at)} · {row.difficulty} · {row.priority}</small>
        <small>Score {row.minimum_score}% · Coverage {row.minimum_coverage}% · Maximum age {row.maximum_age_days} days · Reassess {row.reassess_days} days</small>
        <small>{row.topics.join(', ') || 'Whole form'}{row.target_date ? ' · Target ' + dateLabel(row.target_date) : ''}</small>
      </div></li>)}</ul>}</Paged>
    </Dialog>}
    {archive && <Editor title="Archive competency?" action="Archive requirement" method="DELETE" close={() => setArchive(undefined)} saved={changed}
      path={orgApi(org.id, 'requirements/' + archive.id + '/')} fields={<p>Existing version history and assignments will remain available to authorized users.</p>} />}
  </Panel>
}

function AssignmentEditor({ org, close, changed }: Props & { close(): void }) {
  const [kind, setKind] = useState<keyof typeof assignmentKinds>('review')
  const [requirement, setRequirement] = useState(0)
  const requirements = useWorkspaceQuery<Requirement[]>(orgApi(org.id, 'requirements/'), getAllWorkspacePages<Requirement>)
  const members = useWorkspaceQuery<Member[]>(orgApi(org.id, 'members/'), getAllWorkspacePages<Member>)
  const teams = useWorkspaceQuery<Team[]>(orgApi(org.id, 'teams/'), getAllWorkspacePages<Team>)
  const current = requirements.data?.find((row) => row.id === requirement)
  const options = useWorkspaceQuery<Options>(current ? orgApi(org.id, 'catalogue-options/?skill=' + current.skill) : null)
  const needsAssessment = kind === 'assessment' || kind === 'reassess'
  const targetKey = needsAssessment ? 'assessment_version' : kind === 'practice' ? 'activity' : 'resource'
  const targets = needsAssessment ? options.data?.assessments.filter((row) => row.difficulty === current?.current.difficulty)
    : kind === 'practice' ? options.data?.activities : options.data?.resources
  return <Editor title="Assign learning" action="Create assignment" path={orgApi(org.id, 'assignments/')} close={close} saved={changed}
    read={(data) => ({
      requirement, member: id(data, 'member'), team: id(data, 'team'), kind,
      ...(kind !== 'review' ? { [targetKey]: id(data, 'target') } : {}),
      due_date: text(data, 'due_date') || null, note: text(data, 'note'),
    })}
    fields={<>
      <label>Assigned member<select name="member" required defaultValue=""><option value="">Select an active member</option>
        {members.data?.filter((row) => row.state === 'active').map((row) => <option key={row.id} value={row.id}>{row.name}{row.email ? ' · ' + row.email : ''}</option>)}
      </select></label>
      <label>Requirement<select required value={requirement || ''} onChange={(event) => setRequirement(Number(event.target.value))}><option value="">Select a requirement</option>
        {requirements.data?.filter((row) => !row.archived_at).map((row) => <option key={row.id} value={row.id}>{row.skill_name} · {row.team_name ?? row.job_role_name ?? 'Entire organisation'}</option>)}
      </select></label>
      {!current?.team && <label>Team<select name="team" required={org.role === 'manager'} defaultValue=""><option value="">{org.role === 'manager' ? 'Select a managed team' : 'No team'}</option>
        {teams.data?.filter((row) => !row.archived_at).map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}</select></label>}
      <label>Activity type<select value={kind} onChange={(event) => setKind(event.target.value as keyof typeof assignmentKinds)}>{Object.entries(assignmentKinds).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
      {kind !== 'review' && <label>Catalogue item<select key={targetKey + requirement} name="target" required defaultValue=""><option value="">Select a reviewed item</option>
        {targets?.map((row) => <option key={row.id} value={row.id}>{row.title}</option>)}</select></label>}
      <label>Due date<input name="due_date" type="date" /></label><label>Manager note<textarea name="note" maxLength={500} rows={3} /></label>
    </>} />
}

export function Assignments({ org, changed }: Props) {
  const staff = org.role !== 'member'
  const [editing, setEditing] = useState(false)
  const [mine, setMine] = useState(!staff)
  const [selected, setSelected] = useState<{ row: Assignment; cancel: boolean }>()
  const [material, setMaterial] = useState<Assignment>()
  return <Panel title="Learning assignments" description="Organisation activities are separate from your personal learning plan."
    action={staff && <button className="button primary" onClick={() => setEditing(true)}><Plus size={17} /> Assign learning</button>}>
    {staff && <label className="org-checkbox"><input type="checkbox" checked={mine} onChange={(event) => setMine(event.target.checked)} />Only my assignments</label>}
    <Paged<Assignment> path={orgApi(org.id, 'assignments/' + (mine ? '?mine=true' : ''))}>{(rows) => rows.length ? <ul className="org-list">
      {rows.map((row) => <li key={row.id}><div><strong>{row.target}</strong>
        <small>{assignmentKinds[row.kind as keyof typeof assignmentKinds]} · {row.member_name} · Requirement v{row.requirement_version}</small>
        <small>Due {dateLabel(row.due_date)}{row.completed_at ? ' · Completed ' + dateLabel(row.completed_at) : ''}</small>
        {row.note && <small>{row.note}</small>}
      </div><div className="org-actions"><span className="org-chip">{assignmentStates[row.state]}</span>
        {row.member === org.member_id && row.state === 'open' && <>
          {row.instructions ? <button className="button secondary compact" onClick={() => setMaterial(row)}>Open activity</button> : <Link className="button secondary compact" to={row.link}>Open activity</Link>}
          {(row.kind === 'assessment' || row.kind === 'reassess') ? <Link className="text-link" to={orgUrl(org.id, 'evidence')}>Share completed evidence</Link>
            : <button className="button secondary compact" onClick={() => setSelected({ row, cancel: false })}>Mark complete</button>}</>}
        {staff && row.state === 'open' && (isAdmin(org.role) || row.team) && <button className="button secondary compact" onClick={() => setSelected({ row, cancel: true })}>Cancel assignment</button>}
      </div></li>)}</ul> : <Empty title="No learning assignments in this view" />}</Paged>
    {editing && <AssignmentEditor org={org} close={() => setEditing(false)} changed={changed} />}
    {material && <Dialog title={material.target} onClose={() => setMaterial(undefined)}><div className="org-detail">
      <p>{material.instructions}</p>
      {material.completion_criteria && <p>{material.completion_criteria}</p>}
      {material.resource_url?.startsWith('https://') && <a className="text-link" href={material.resource_url} target="_blank" rel="noreferrer">Open reviewed resource</a>}
      <Link className="text-link" to="/learning">Open personal Learning Plan</Link>
    </div></Dialog>}
    {selected && <Editor title={selected.cancel ? 'Cancel assignment?' : 'Record your completion?'}
      action={selected.cancel ? 'Cancel assignment' : 'Record completion'} method={selected.cancel ? 'DELETE' : 'PATCH'}
      path={orgApi(org.id, 'assignments/' + selected.row.id + '/')} close={() => setSelected(undefined)} saved={changed}
      fields={<p>{selected.cancel ? selected.row.target + ' will be marked cancelled.' : 'Your completion will be labelled self-reported.'}</p>} />}
  </Panel>
}

export function Evidence({ org, changed }: Props) {
  const [selected, setSelected] = useState<AssessmentEvidence>()
  return <Panel title="My evidence" description="Choose which completed standard assessments this organisation can use.">
    <p className="org-note"><LockKeyhole size={18} /> Sharing shows the score, date, version and coverage where your requirements apply. Owners, administrators and the managers of your assigned teams can see relevant observations. Withdrawal removes the result from future views and exports.</p>
    <Paged<AssessmentEvidence> path={orgApi(org.id, 'evidence/')}>{(rows) => rows.length ? <ul className="org-list">
      {rows.map((row) => <li key={row.id}><div><strong>{row.assessment}</strong><small>{row.skill} · {dateLabel(row.completed_at)} · {row.score}% observed</small></div>
        <div className="org-actions"><Status value={row.grant ? 'shared' : 'private'} /><button className="button secondary compact" onClick={() => setSelected(row)}>{row.grant ? 'Withdraw sharing' : 'Share observation'}</button></div></li>)}
    </ul> : <Empty title="No shareable assessment observations">Completed standard assessments for applicable required skills will appear here.</Empty>}</Paged>
    {selected && <Editor title={selected.grant ? 'Withdraw evidence sharing?' : 'Share this assessment observation?'}
      action={selected.grant ? 'Withdraw sharing' : 'Share with organisation'} method={selected.grant ? 'DELETE' : 'POST'}
      path={orgApi(org.id, 'evidence/' + (selected.grant ? selected.grant + '/' : ''))}
      close={() => setSelected(undefined)} saved={changed} read={selected.grant ? undefined : () => ({ result: selected.id })}
      fields={<p>{selected.grant ? 'This removes the observation from future reports. Copies people already downloaded cannot be recalled.' : selected.assessment + ' will contribute to authorized competency reports for ' + org.name + '.'}</p>} />}
  </Panel>
}

