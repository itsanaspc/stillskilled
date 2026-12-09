import { useEffect, useRef, useState, type FormEvent } from 'react'
import { BarChart3, BookOpenCheck, BriefcaseBusiness, Building2, ClipboardCheck, FileText, Home, LockKeyhole, MailPlus, Plus, Settings, Target, Users, UsersRound } from 'lucide-react'
import { Link, NavLink, useLocation, useNavigate, useParams, useSearchParams } from 'react-router'
import { Empty, FormError, PageHeader, Panel } from '../components/UI'
import { useWorkspaceQuery } from '../hooks/useWorkspaceQuery'
import { describeError, mutate } from '../services/apiClient'
import { QueryView } from '../features/workspace/WorkspaceUI'
import { isAdmin, orgApi, orgUrl, refreshDirectory, roles, watchDirectory, type Organisation as Org } from '../features/organisations/api'
import { Editor, strings } from '../features/organisations/ui'
import { Groups, Members, SettingsPage } from '../features/organisations/People'
import { Assignments, Evidence, Requirements } from '../features/organisations/Competency'
import { Overview, Reports } from '../features/organisations/Reports'
import type { Page } from '../types/workspace'


const kinds = { company: 'Company', education: 'Educational institution', training: 'Training centre', startup: 'Startup', other: 'Other' }

export function OrganisationFields({ org }: { org?: Org }) {
  return <>
    <div className="org-form-grid">
      <label>Organisation name<input name="name" maxLength={120} defaultValue={org?.name} required /></label>
      <label>Workspace slug<input name="slug" maxLength={80} pattern="[A-Za-z0-9_\-]+" defaultValue={org?.slug} required /></label>
      <label>Organisation type<select name="kind" defaultValue={org?.kind ?? 'company'}>{Object.entries(kinds).map(([key, label]) => <option value={key} key={key}>{label}</option>)}</select></label>
      <label>Industry<input name="industry" maxLength={100} defaultValue={org?.industry} /></label>
    </div>
    <label>Website<input name="website" type="url" maxLength={200} defaultValue={org?.website} /></label>
    <label>Description<textarea name="description" maxLength={1500} rows={3} defaultValue={org?.description} /></label>
    {org?.role === 'owner' && <label className="org-checkbox"><input name="manager_requirements" type="checkbox" defaultChecked={org.manager_requirements} />Allow team managers to define requirements for their teams</label>}
  </>
}

function Directory() {
  const [params, setParams] = useSearchParams()
  const navigate = useNavigate()
  const [page, setPage] = useState(1)
  const query = useWorkspaceQuery<Page<Org>>('me/organisations/?page=' + page)
  useEffect(() => watchDirectory(query.reload), [query.reload])
  const create = params.get('create') === '1'
  return <div className="organisation-page">
    <div className="org-banner"><span className="org-banner-icon"><Building2 size={28} /></span>
      <PageHeader title="Organisation workspaces" description="Manage teams, define competencies and track shared assessment evidence." action={<>
        <Link className="button secondary" to="/organisation/join"><MailPlus size={17} /> Join organisation</Link>
        <button className="button primary" onClick={() => setParams({ create: '1' })}><Plus size={17} /> Create organisation</button>
      </>} />
    </div>
    <Panel title="Your workspaces">
      <QueryView query={query} label="Loading organisations…">
        {query.data?.results.length ? <div className="org-directory">{query.data.results.map((org) =>
          <article className="org-workspace-card" key={org.id}>
            <span className="section-icon"><Building2 size={20} /></span>
            <div><h3>{org.name}</h3><p>{kinds[org.kind as keyof typeof kinds]} · {roles[org.role]}</p>
              {org.state === 'pending' ? <p>Awaiting administrator identity confirmation</p> : org.archived_at ? <><p>Archived</p><Link className="text-link" to={orgUrl(org.id)}>View archived workspace</Link></> : <Link className="text-link" to={orgUrl(org.id)}>Open workspace</Link>}
            </div>
          </article>)}</div> : <Empty title="You haven’t joined an organisation yet">Create a workspace or use an invitation link to join one.</Empty>}
        {query.data && (query.data.previous || query.data.next) && <div className="org-actions">
          <button className="button secondary" disabled={!query.data.previous} onClick={() => setPage(page - 1)}>Previous</button>
          <button className="button secondary" disabled={!query.data.next} onClick={() => setPage(page + 1)}>Next</button>
        </div>}
      </QueryView>
    </Panel>
    {create && <Editor<Org> title="Create organisation" action="Create workspace" path="organisations/" close={() => setParams({})}
      fields={<OrganisationFields />} read={(data) => strings(data, 'name', 'slug', 'kind', 'industry', 'website', 'description')} saved={(org) => {
        refreshDirectory()
        navigate(orgUrl(org.id), { replace: true })
      }} />}
  </div>
}

function Join() {
  const location = useLocation()
  const navigate = useNavigate()
  const [token, setToken] = useState(() => location.hash.slice(1))
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  const flight = useRef<AbortController | null>(null)
  useEffect(() => () => flight.current?.abort(), [])
  async function accept(event: FormEvent) {
    event.preventDefault()
    if (flight.current) return
    setPending(true)
    setError('')
    const controller = new AbortController()
    flight.current = controller
    try {
      const code = token.trim().split('#').at(-1) ?? ''
      await mutate('organisations/accept/', 'POST', { token: code }, controller.signal)
      if (controller.signal.aborted) return
      refreshDirectory()
      navigate('/organisation', { replace: true })
    } catch (failure) {
      if (!controller.signal.aborted) setError(describeError(failure))
    } finally {
      if (!controller.signal.aborted) setPending(false)
      flight.current = null
    }
  }
  return <div className="organisation-page"><PageHeader title="Join an organisation" description="Use the invitation link provided by your organisation." />
    <Panel title="Accept an invitation">
      <form className="form-stack org-join" onSubmit={(event) => void accept(event)}>
        {!location.hash && <label>Invitation link or code<input required value={token} onChange={(event) => setToken(event.target.value)} autoComplete="off" maxLength={350} /></label>}
        <p className="org-note">Sign in with the account named on the invitation. An administrator must confirm your identity before you can access the workplace.</p>
        <FormError error={error} /><button className="button primary" disabled={pending || !token.trim()}>{pending ? 'Accepting…' : 'Accept invitation'}</button>
      </form>
    </Panel>
  </div>
}

const sections = [
  { id: '', label: 'Overview', icon: Home },
  { id: 'members', label: 'Members', icon: Users, staff: true },
  { id: 'teams', label: 'Teams', icon: UsersRound },
  { id: 'job-roles', label: 'Job roles', icon: BriefcaseBusiness, admin: true },
  { id: 'requirements', label: 'Competencies', icon: Target },
  { id: 'assignments', label: 'Assignments', icon: ClipboardCheck },
  { id: 'analytics', label: 'Analytics', icon: BarChart3, staff: true },
  { id: 'reports', label: 'Reports', icon: FileText, staff: true },
  { id: 'evidence', label: 'My evidence', icon: LockKeyhole },
  { id: 'settings', label: 'Settings', icon: Settings, admin: true },
]

function Workspace({ org, section, reload }: { org: Org; section: string; reload(): void }) {
  const [revision, setRevision] = useState(0)
  const changed = () => setRevision((value) => value + 1)
  const staff = org.role !== 'member'
  const admin = isAdmin(org.role)
  const visible = sections.filter((entry) => (!entry.admin || admin) && (!entry.staff || staff))
  let content
  switch (section) {
    case '': content = <Overview org={org} />; break
    case 'analytics': content = <Overview org={org} analytics />; break
    case 'members': content = <Members org={org} changed={changed} />; break
    case 'teams': content = <Groups org={org} changed={changed} />; break
    case 'job-roles': content = <Groups org={org} changed={changed} jobs />; break
    case 'requirements': content = <Requirements org={org} changed={changed} />; break
    case 'assignments': content = <Assignments org={org} changed={changed} />; break
    case 'evidence': content = <Evidence org={org} changed={changed} />; break
    case 'reports': content = <Reports org={org} />; break
    case 'settings': content = <SettingsPage org={org} changed={reload} fields={<OrganisationFields org={org} />} />; break
  }
  return <div className="organisation-page">
    <div className="org-banner">
      <span className="org-banner-icon"><Building2 size={26} /></span>
      <PageHeader title={org.name} description={kinds[org.kind as keyof typeof kinds] + (org.industry ? ' · ' + org.industry : '')}
        action={<span className="org-role"><BookOpenCheck size={16} />{roles[org.role]}</span>} />
    </div>
    {org.archived_at ? <Panel title="Archived workspace"><p>This organisation is closed to members. The archive preserves existing records.</p><Link className="text-link" to="/organisation">Return to your workspaces</Link></Panel> : <>
      <nav className="org-nav" aria-label="Organisation">
        {visible.map(({ id, label, icon: Icon }) => <NavLink end key={id} to={orgUrl(org.id, id)}><Icon size={16} />{label}</NavLink>)}
      </nav>
      <div className="org-section" key={section + revision}>{visible.some((entry) => entry.id === section) && content || <Empty title="This section is unavailable"><Link to={orgUrl(org.id)}>Open organisation overview</Link></Empty>}</div>
      <p className="org-personal-note"><LockKeyhole size={14} /> Recalla uses your personal learning context.</p>
    </>}
  </div>
}

function SelectedWorkspace({ id, section }: { id: string; section: string }) {
  const query = useWorkspaceQuery<Org>(orgApi(id))
  useEffect(() => { if (query.error) refreshDirectory() }, [query.error])
  if (query.error) return <Panel title="Organisation unavailable">
    <p role="alert">{query.error}</p>
    <Link className="text-link" to="/organisation">Return to your workspaces</Link>
  </Panel>
  return <QueryView query={query} label="Loading organisation…">
    {query.data && <Workspace org={query.data} section={section} reload={query.reload} />}
  </QueryView>
}

export default function Organisation() {
  const { orgId, section } = useParams()
  const { pathname } = useLocation()
  if (pathname === '/organisation/join') return <Join />
  if (orgId) return <SelectedWorkspace key={orgId} id={orgId} section={section ?? ''} />
  return <Directory />
}
