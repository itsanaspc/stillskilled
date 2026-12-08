import { useState } from 'react'
import { Archive, ArchiveRestore, Pencil, Plus, Search } from 'lucide-react'
import { Link } from 'react-router'
import { Empty, PageHeader } from '../components/UI'
import { AddSkillDialog, CategoryOptions, EditPortfolioDialog, useCategories } from '../features/skills/SkillEditor'
import { RetentionCell } from '../features/retention/RetentionSummary'
import { useRetentionRows } from '../features/retention/useRetentionRows'
import { dateTimeLabel, proficiencyLabel } from '../features/workspace/display'
import { ConfirmAction, Pager, QueryView } from '../features/workspace/WorkspaceUI'
import { useWorkspaceQuery } from '../hooks/useWorkspaceQuery'
import { workspaceApi, workspacePath } from '../services/workspaceApi'
import type { Page, TrackedSkill } from '../types/workspace'

export default function Skills() {
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState('')
  const [scope, setScope] = useState('active')
  const [sort, setSort] = useState('name')
  const [page, setPage] = useState(1)
  const [adding, setAdding] = useState(false)
  const [editing, setEditing] = useState<TrackedSkill>()
  const [archiving, setArchiving] = useState<TrackedSkill>()
  const [status, setStatus] = useState('')
  const categories = useCategories()
  const portfolio = useWorkspaceQuery<Page<TrackedSkill>>(workspacePath.portfolio({ q: search, category, status: scope, sort, page }))
  const retention = useRetentionRows(portfolio.data?.results.map((row) => row.id) ?? [])

  function saved(message: string) {
    setStatus(message)
    setAdding(false)
    setEditing(undefined)
    setArchiving(undefined)
    setPage(1)
    portfolio.reload()
    retention.reload()
  }

  return <>
    <PageHeader title="My Skills" description="Manage your skills, learning objectives and self-reported proficiency." action={<button className="button primary" onClick={() => setAdding(true)}><Plus size={18} /> Add skill</button>} />
    {status && <p className="success-note" role="status">{status}</p>}
    <section className="panel table-panel" aria-label="Tracked skills">
      <div className="table-toolbar">
        <label className="search"><Search size={18} /><input type="search" aria-label="Search skills" value={search} maxLength={100} placeholder="Search skills…" onChange={(event) => { setSearch(event.target.value); setPage(1) }} /></label>
        <select aria-label="Filter by category" value={category} onChange={(event) => { setCategory(event.target.value); setPage(1) }}><option value="">All categories</option><CategoryOptions categories={categories.data ?? []} /></select>
        <select aria-label="Skill status" value={scope} onChange={(event) => { setScope(event.target.value); setPage(1) }}><option value="active">Active skills</option><option value="archived">Archived skills</option><option value="all">All statuses</option></select>
        <select aria-label="Sort skills" value={sort} onChange={(event) => { setSort(event.target.value); setPage(1) }}><option value="name">Name A–Z</option><option value="recent">Recently practised</option><option value="added">Recently added</option></select>
      </div>
      {categories.error && <QueryView query={categories}>{null}</QueryView>}
      <QueryView query={portfolio}>
        {portfolio.data && (portfolio.data.results.length ? <>
          <div className="table-scroll" tabIndex={0} role="region" aria-label="Skill portfolio table">
            <table><thead><tr><th>Skill</th><th>Self-reported proficiency</th><th>Priority</th><th>Last practice</th><th>Retention</th><th>Actions</th></tr></thead>
              <tbody>{portfolio.data.results.map((tracked) => <tr key={tracked.id}>
                <td><Link className="cell-title" to={'/skills/' + tracked.id}>{tracked.skill.name}</Link><small>{tracked.skill.category.name}{tracked.is_archived && ' · Archived'}{tracked.skill.source === 'private' && ' · Private'}</small></td>
                <td>{proficiencyLabel(tracked.proficiency)}</td><td className="priority-label">{tracked.priority}</td>
                <td>{dateTimeLabel(tracked.last_practised_at)}</td>
                <td className="retention-cell"><RetentionCell row={retention.byTrack.get(tracked.id)} loading={retention.loading} unavailable={Boolean(retention.error)} /></td>
                <td><div className="row-actions">
                  <button className="icon-button" aria-label={'Edit ' + tracked.skill.name} onClick={() => setEditing(tracked)}><Pencil size={16} /></button>
                  <button className="icon-button" aria-label={(tracked.is_archived ? 'Restore ' : 'Archive ') + tracked.skill.name} onClick={() => setArchiving(tracked)}>{tracked.is_archived ? <ArchiveRestore size={16} /> : <Archive size={16} />}</button>
                </div></td>
              </tr>)}</tbody>
            </table>
          </div>
          <Pager result={portfolio.data} page={page} onPage={setPage} />
        </> : <Empty title={search || category ? 'No matching skills' : scope === 'archived' ? 'No archived skills' : 'Your skill portfolio is empty'}>
          {scope !== 'archived' && <button className="text-link" onClick={() => setAdding(true)}>Browse the skill catalogue</button>}
        </Empty>)}
      </QueryView>
    </section>
    {adding && <AddSkillDialog onClose={() => setAdding(false)} onSave={() => {
      setSearch(''); setCategory(''); setScope('active'); saved('Skill added to your portfolio.')
    }} />}
    {editing && <EditPortfolioDialog tracked={editing} onClose={() => setEditing(undefined)} onSave={() => saved('Skill updated.')} />}
    {archiving && <ConfirmAction title={(archiving.is_archived ? 'Restore ' : 'Archive ') + archiving.skill.name + '?'}
      action={archiving.is_archived ? 'Restore skill' : 'Archive skill'} execute={() => workspaceApi.setArchived(archiving.id, !archiving.is_archived)}
      onClose={() => setArchiving(undefined)} onSuccess={() => saved(archiving.is_archived ? 'Skill restored.' : 'Skill archived.')}>
      {archiving.is_archived ? 'This skill will return to your active portfolio.' : 'Practice and evidence will remain in your history.'}
    </ConfirmAction>}
  </>
}
