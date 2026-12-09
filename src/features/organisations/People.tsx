import { useState, type ReactNode } from 'react'
import { Copy, Plus, Search, UsersRound } from 'lucide-react'
import { Link, useNavigate } from 'react-router'
import { Dialog, Empty, Panel } from '../../components/UI'
import { useWorkspaceQuery } from '../../hooks/useWorkspaceQuery'
import { getAllWorkspacePages } from '../../services/workspaceApi'
import { QueryView } from '../workspace/WorkspaceUI'
import { dateLabel, isAdmin, orgApi, orgUrl, refreshDirectory, roles, type Invitation, type Member, type Named, type Organisation, type Role, type Team } from './api'
import { Editor, Paged, Status, id, strings, text } from './ui'

type Props = { org: Organisation; changed(): void }
type Prompt = { title: string; action: string; path: string; method?: 'POST' | 'PATCH' | 'DELETE'; fields: ReactNode; read?(data: FormData): object }

function RoleOptions({ owner }: { owner: boolean }) {
  return <>{(['member', 'manager', ...(owner ? ['admin'] : [])] as Role[]).map((role) => <option key={role} value={role}>{roles[role]}</option>)}</>
}

export function Members({ org, changed }: Props) {
  const admin = isAdmin(org.role)
  const [query, setQuery] = useState({ q: '', role: '', team: '' })
  const [prompt, setPrompt] = useState<Prompt>()
  const [selected, setSelected] = useState<number>()
  const [invite, setInvite] = useState(false)
  const [link, setLink] = useState('')
  const [copied, setCopied] = useState(false)
  const [revision, setRevision] = useState(0)
  const teams = useWorkspaceQuery<Team[]>(orgApi(org.id, 'teams/'), getAllWorkspacePages<Team>)
  const detail = useWorkspaceQuery<Member>(selected ? orgApi(org.id, 'members/' + selected + '/') : null)
  const filters = new URLSearchParams(Object.entries(query).filter(([, value]) => value))
  const memberPath = orgApi(org.id, 'members/' + (filters.size ? '?' + filters : ''))
  const canManage = (row: Member) => admin && row.id !== org.member_id && row.role !== 'owner' && (row.role !== 'admin' || org.role === 'owner')
  async function copy() {
    try { await navigator.clipboard.writeText(link); setCopied(true) }
    catch { setCopied(false) }
  }
  return <>
    <Panel title="Members" description={admin ? 'Review access and confirm new members.' : 'People in the teams you manage.'}
      action={admin && <button className="button primary" onClick={() => setInvite(true)}><Plus size={17} /> Invite member</button>}>
      <div className="org-filters">
        <label><Search size={16} /> Search members<input value={query.q} maxLength={100} onChange={(event) => setQuery({ ...query, q: event.target.value })} /></label>
        <label>Membership role<select value={query.role} onChange={(event) => setQuery({ ...query, role: event.target.value })}>
          <option value="">All roles</option>{Object.entries(roles).map(([key, value]) => <option key={key} value={key}>{value}</option>)}
        </select></label>
        <label>Team<select value={query.team} onChange={(event) => setQuery({ ...query, team: event.target.value })}><option value="">All teams</option>{teams.data?.map((team) => <option value={team.id} key={team.id}>{team.name}</option>)}</select></label>
      </div>
      <Paged<Member> path={memberPath}>{(rows) => rows.length ? <ul className="org-list">
        {rows.map((row) => <li key={row.id}><div><button className="org-link" onClick={() => setSelected(row.id)}>{row.name}</button>{row.email && <small>{row.email}</small>}</div>
          <div className="org-actions"><span className="org-chip">{roles[row.role]}</span><Status value={row.state} />
            {canManage(row) && row.state === 'pending' && <button className="button secondary compact" onClick={() => setPrompt({
              title: 'Confirm member identity', action: 'Activate membership', path: orgApi(org.id, 'members/' + row.id + '/activate/'),
              fields: <><p>The email on the account is unverified. Check that {row.name} is the intended person through an independent, trusted channel.</p><label className="org-checkbox"><input type="checkbox" name="confirmed" required />I confirmed this person’s identity independently.</label></>,
              read: (data) => ({ identity_confirmed: data.has('confirmed') }),
            })}>Confirm identity</button>}
            {canManage(row) && row.state === 'active' && <button className="button secondary compact" onClick={() => setPrompt({
              title: 'Change membership role', action: 'Save role', path: orgApi(org.id, 'members/' + row.id + '/'), method: 'PATCH',
              fields: <label>Role<select name="role" defaultValue={row.role}><RoleOptions owner={org.role === 'owner'} /></select></label>, read: (data) => strings(data, 'role'),
            })}>Change role</button>}
            {canManage(row) && row.state !== 'removed' && <button className="button secondary compact" onClick={() => setPrompt({
              title: 'Remove member?', action: 'Remove membership', path: orgApi(org.id, 'members/' + row.id + '/'), method: 'DELETE',
              fields: <p>{row.name} will lose access to this organisation. Their personal workspace is independent.</p>,
            })}>Remove</button>}
          </div></li>)}</ul> : <Empty title="No members match this view" />}</Paged>
    </Panel>
    {admin && <Panel title="Invitations" description="Send invitation links through a channel you trust.">
      <Paged<Invitation> key={revision} path={orgApi(org.id, 'invitations/')}>{(rows) => rows.length ? <ul className="org-list">
        {rows.map((row) => <li key={row.id}><div><strong>{row.email}</strong><small>{roles[row.role]} · Expires {dateLabel(row.expires_at)}</small></div>
          <div className="org-actions"><Status value={row.state} />{row.state === 'pending' && <button className="button secondary compact" onClick={() => setPrompt({
            title: 'Revoke invitation?', action: 'Revoke link', method: 'DELETE', path: orgApi(org.id, 'invitations/' + row.id + '/'), fields: <p>The link for {row.email} will stop working.</p>,
          })}>Revoke</button>}</div></li>)}</ul> : <Empty title="No invitations yet" />}</Paged>
    </Panel>}
    {selected && <Dialog title="Member details" onClose={() => setSelected(undefined)}>
      <QueryView query={detail}>{detail.data && <div className="org-detail"><h3>{detail.data.name}</h3><p>{roles[detail.data.role]} · {detail.data.state}</p>
        {detail.data.email && <p>{detail.data.email}</p>}
        <p>Teams · {detail.data.teams?.map((team) => team.name).join(', ') || 'None'}</p>
        {detail.data.job_roles && <p>Job roles · {detail.data.job_roles.map((job) => job.name).join(', ') || 'None'}</p>}
        {detail.data.state === 'active' && <Link className="text-link" to={orgUrl(org.id, 'reports') + '?member=' + detail.data.id} onClick={() => setSelected(undefined)}>View authorized competency report</Link>}
      </div>}</QueryView>
    </Dialog>}
    {prompt && <Editor {...prompt} close={() => setPrompt(undefined)} saved={changed} />}
    {invite && <Editor<Invitation> title="Invite a member" action="Create invitation link" path={orgApi(org.id, 'invitations/')} close={() => setInvite(false)}
      read={(data) => ({ ...strings(data, 'email', 'role'), team: id(data, 'team'), expires_hours: Number(text(data, 'expires_hours')) })}
      fields={<><label>Intended email<input type="email" name="email" maxLength={254} required /></label>
        <label>Role<select name="role"><RoleOptions owner={org.role === 'owner'} /></select></label>
        <label>Team<select name="team"><option value="">No team</option>{teams.data?.filter((team) => !team.archived_at).map((team) => <option key={team.id} value={team.id}>{team.name}</option>)}</select></label>
        <label>Expires after (hours)<input name="expires_hours" type="number" min={1} max={168} defaultValue={72} required /></label>
        <p className="field-hint">The recipient claims the invitation first. An administrator confirms their identity before activation.</p>
      </>} saved={(row) => {
        setInvite(false)
        setRevision(revision + 1)
        setCopied(false)
        setLink(window.location.origin + '/organisation/join#' + row.token)
      }} />}
    {link && <Dialog title="Invitation link" onClose={() => setLink('')}><div className="org-detail">
      <p>Copy this link and share it directly with the intended recipient.</p>
      <label>Invitation link<input readOnly value={link} onFocus={(event) => event.target.select()} /></label>
      <button className="button primary" onClick={() => void copy()}><Copy size={16} /> Copy invitation link</button>
      {copied && <p role="status">Invitation link copied.</p>}
    </div></Dialog>}
  </>
}

function GroupMembers({ org, group, jobs, changed }: Props & { group: Named; jobs: boolean }) {
  const [prompt, setPrompt] = useState<Prompt>()
  const admin = isAdmin(org.role)
  const base = orgApi(org.id, (jobs ? 'job-roles/' : 'teams/') + group.id + '/members/')
  const members = useWorkspaceQuery<Member[]>(admin ? orgApi(org.id, 'members/') : null, getAllWorkspacePages<Member>)
  const assigned = useWorkspaceQuery<Member[]>(base, getAllWorkspacePages<Member>)
  return <>
    <QueryView query={assigned}>{assigned.data && <>
      {assigned.data.length ? <ul className="org-list">{assigned.data.map((row) => <li key={row.id}><strong>{row.name}</strong>
        <div className="org-actions"><span className="org-chip">{roles[row.role]}</span>{admin && <button className="button secondary compact" onClick={() => setPrompt({
          title: 'Remove ' + row.name + '?', action: 'Remove assignment', path: base + row.id + '/', method: 'DELETE', fields: <p>This only removes the person from {group.name}.</p>,
        })}>Remove</button>}</div></li>)}</ul> : <Empty title="No members assigned" />}
      {admin && !group.archived_at && <button className="button secondary" onClick={() => setPrompt({
        title: jobs ? 'Assign job role' : 'Add team member', action: 'Assign member', path: base,
        fields: <label>Active member<select name="member" defaultValue="" required><option value="">Select a member</option>{members.data?.filter((row) => row.state === 'active' && !assigned.data?.some((item) => item.id === row.id)).map((row) => <option key={row.id} value={row.id}>{row.name} · {roles[row.role]}</option>)}</select></label>,
        read: (data) => ({ member: id(data, 'member') }),
      })}><Plus size={16} /> Assign member</button>}
    </>}</QueryView>
    {prompt && <Editor {...prompt} close={() => setPrompt(undefined)} saved={() => { setPrompt(undefined); assigned.reload(); changed() }} />}
  </>
}

export function Groups({ org, changed, jobs = false }: Props & { jobs?: boolean }) {
  const resource = jobs ? 'job-roles/' : 'teams/'
  const title = jobs ? 'Job role' : 'Team'
  const admin = isAdmin(org.role)
  const staff = org.role !== 'member'
  const [prompt, setPrompt] = useState<Prompt>()
  const [selected, setSelected] = useState<Named>()
  const [revision, setRevision] = useState(0)
  function edit(row?: Named) {
    setPrompt({
      title: (row ? 'Edit ' : 'Create ') + title.toLowerCase(), action: row ? 'Save changes' : 'Create ' + title.toLowerCase(),
      method: row ? 'PATCH' : 'POST', path: orgApi(org.id, resource + (row ? row.id + '/' : '')),
      read: (data) => strings(data, ...(jobs ? ['name', 'description'] : ['name', 'department', 'description'])),
      fields: <><label>Name<input name="name" maxLength={120} defaultValue={row?.name} required /></label>
        {!jobs && <label>Department<input name="department" maxLength={100} defaultValue={(row as Team | undefined)?.department} /></label>}
        <label>Description<textarea name="description" rows={3} maxLength={1500} defaultValue={row?.description} /></label></>,
    })
  }
  return <Panel title={title + 's'} description={jobs ? 'Assign competency profiles independently of access roles.' : 'Group colleagues by team or department.'}
    action={admin && <button className="button primary" onClick={() => edit()}><Plus size={17} /> Create {title.toLowerCase()}</button>}>
    <Paged<Team> key={revision} path={orgApi(org.id, resource)}>{(rows) => rows.length ? <ul className="org-list">
      {rows.map((row) => <li key={row.id}><div>{staff ? <button className="org-link" onClick={() => setSelected(row)}>{row.name}</button> : <strong>{row.name}</strong>}
        {row.department && <small>{row.department}</small>}
        {row.description && <small>{row.description}</small>}
      </div><div className="org-actions">{row.archived_at ? <Status value="archived" /> : <>
        {row.member_count !== undefined && <span className="org-chip"><UsersRound size={15} />{row.member_count} members · {row.managers?.length ?? 0} managers</span>}
        {staff && !jobs && <Link className="button secondary compact" to={orgUrl(org.id, 'analytics') + '?team=' + row.id}>Coverage</Link>}
        {admin && <><button className="button secondary compact" onClick={() => edit(row)}>Edit</button>
          <button className="button secondary compact" onClick={() => setPrompt({
            title: 'Archive ' + title.toLowerCase() + '?', action: 'Archive', path: orgApi(org.id, resource + row.id + '/'), method: 'DELETE',
            fields: <p>This removes {row.name} from active competency scope and retains its records.</p>,
          })}>Archive</button></>}
      </>}</div></li>)}</ul> : <Empty title={'No ' + title.toLowerCase() + 's yet'} />}</Paged>
    {selected && <Dialog title={selected.name} onClose={() => setSelected(undefined)}><div className="org-detail">
      {selected.description && <p>{selected.description}</p>}
      <GroupMembers org={org} group={selected} jobs={jobs} changed={() => setRevision((old) => old + 1)} />
    </div></Dialog>}
    {prompt && <Editor {...prompt} close={() => setPrompt(undefined)} saved={changed} />}
  </Panel>
}

export function SettingsPage({ org, changed, fields }: Props & { fields: ReactNode }) {
  const navigate = useNavigate()
  const [prompt, setPrompt] = useState<Prompt>()
  const members = useWorkspaceQuery<Member[]>(org.role === 'owner' ? orgApi(org.id, 'members/') : null, getAllWorkspacePages<Member>)
  return <>
    <Panel title="Organisation settings" action={<button className="button primary" onClick={() => setPrompt({
      title: 'Edit organisation', action: 'Save changes', path: orgApi(org.id), method: 'PATCH', fields,
      read: (data) => ({ ...strings(data, 'name', 'slug', 'kind', 'website', 'industry', 'description'), ...(org.role === 'owner' ? { manager_requirements: data.has('manager_requirements') } : {}) }),
    })}>Edit settings</button>}>
      <dl className="org-definitions"><div><dt>Workspace slug</dt><dd>{org.slug}</dd></div>
        <div><dt>Team manager requirement editing</dt><dd>{org.manager_requirements ? 'Enabled for assigned teams' : 'Owner and administrators only'}</dd></div>
        <div><dt>Description</dt><dd>{org.description || 'No description'}</dd></div></dl>
    </Panel>
    {org.role === 'owner' && <Panel title="Ownership and archive">
      <div className="org-actions">
        <button className="button secondary" onClick={() => setPrompt({
          title: 'Transfer ownership', action: 'Transfer ownership', path: orgApi(org.id, 'ownership/transfer/'),
          fields: <><p>You will become an administrator. The selected active member will become the owner.</p>
            <label>New owner<select name="member" required defaultValue=""><option value="">Select an active member</option>{members.data?.filter((row) => row.id !== org.member_id && row.state === 'active').map((row) => <option key={row.id} value={row.id}>{row.name} · {row.email}</option>)}</select></label></>,
          read: (data) => ({ member: id(data, 'member') }),
        })}>Transfer ownership</button>
        <button className="button secondary" onClick={() => setPrompt({
          title: 'Archive organisation?', action: 'Archive organisation', path: orgApi(org.id, 'ownership/archive/'),
          fields: <p>Members will lose access to the workspace and its reports. Their personal accounts and skill history will be retained.</p>,
        })}>Archive organisation</button>
      </div>
    </Panel>}
    {prompt && <Editor {...prompt} close={() => setPrompt(undefined)} saved={() => {
      refreshDirectory()
      if (prompt.path.endsWith('/archive/')) navigate('/organisation')
      else { setPrompt(undefined); changed() }
    }} />}
  </>
}

