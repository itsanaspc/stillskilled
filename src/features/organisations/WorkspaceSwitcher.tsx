import { useEffect } from 'react'
import { Building2 } from 'lucide-react'
import { useMatch, useNavigate } from 'react-router'
import { useWorkspaceQuery } from '../../hooks/useWorkspaceQuery'
import { getAllWorkspacePages } from '../../services/workspaceApi'
import { orgUrl, roles, watchDirectory, type Organisation } from './api'

export function WorkspaceSwitcher() {
  const match = useMatch('/organisation/:id/*')
  const directory = useMatch('/organisation/*')
  const navigate = useNavigate()
  const { data, reload } = useWorkspaceQuery<Organisation[]>('me/organisations/', getAllWorkspacePages<Organisation>)
  useEffect(() => watchDirectory(reload), [reload])
  const memberships = data?.filter((row) => row.state === 'active' && !row.archived_at) ?? []
  const id = match?.params.id
  const selected = id && memberships.some((row) => row.id === id) ? orgUrl(id) : directory ? '/organisation' : '/dashboard'
  return <label className="org-switcher">
    <Building2 size={17} aria-hidden="true" />
    <span className="recalla-sr-only">Switch workspace</span>
    <select value={selected} onChange={(event) => navigate(event.target.value)}>
      <option value="/dashboard">Personal workspace</option>
      {memberships.map((row) => <option key={row.id} value={orgUrl(row.id)}>{row.name} · {roles[row.role]}</option>)}
      <option value="/organisation">Manage organisations</option>
      <option value="/organisation?create=1">Create organisation</option>
      <option value="/organisation/join">Join organisation</option>
    </select>
  </label>
}
