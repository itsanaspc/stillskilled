import { request } from '../../services/apiClient'

export type Role = 'owner' | 'admin' | 'manager' | 'member'
export type Organisation = {
  id: string; slug: string; name: string; kind: string; description: string; industry: string; website: string
  role: Role; state: 'pending' | 'active'; member_id: number; archived_at: string | null; manager_requirements: boolean
}
export type Named = { id: number; name: string; description: string; archived_at: string | null }
export type Team = Named & { department: string; member_count?: number; managers?: number[] }
export type Member = {
  id: number; role: Role; name: string; email?: string; state: 'active' | 'pending' | 'removed'
  teams?: Named[]; job_roles?: Named[]
}
export type Invitation = { id: number; role: Role; email: string; state: string; expires_at: string; token?: string }
export type RequirementVersion = {
  number: number; topics: string[]; difficulty: string; minimum_score: number; minimum_coverage: number
  maximum_age_days: number; reassess_days: number; priority: string; target_date: string | null; created_at: string
}
export type Requirement = {
  id: number; skill: number; skill_name: string; team: number | null; team_name: string | null
  job_role: number | null; job_role_name: string | null; archived_at: string | null; current: RequirementVersion
}
export type AssessmentEvidence = {
  id: number; grant: number | null; score: string; skill: string; assessment: string; completed_at: string
}
export type Assignment = {
  id: number; member: number; member_name: string; requirement: number; requirement_version: number; team: number | null
  kind: string; target: string; link: string; skill: number; skill_name: string; note: string
  created_at: string; due_date: string | null; state: 'open' | 'self_reported' | 'graded' | 'cancelled'; completed_at: string | null
  instructions?: string; completion_criteria?: string; resource_url?: string
}
export type Outcome = {
  member: number; member_name: string; requirement: number; version: number; skill: string; status: string; explanation: string
  observed_score?: string; observed_coverage?: number; observed_at?: string; reassess_at?: string
  assessment?: string; assessment_version?: number
}
export type Coverage = { pairs: number; qualifying: number; current_qualifying: number; statuses: Record<string, number> }
export type Summary = {
  active_members: number; teams: number; requirements: number; coverage: Coverage
  assignments: number; completed_assignments: number; upcoming_reassessments: number
  team_coverage: (Coverage & { id: number; name: string })[]; upcoming: Outcome[]; review: Outcome[]
  activity?: { event: string; created_at: string }[]
}
export type Options = {
  topics: string[]; assessments: { id: number; title: string; difficulty: string }[]
  resources: { id: number; title: string }[]; activities: { id: number; title: string }[]
}
export const roles: Record<Role, string> = { owner: 'Owner', admin: 'Administrator', manager: 'Team manager', member: 'Member' }
export const statusLabels: Record<string, string> = {
  met: 'Requirement met', below: 'Below requirement', outdated: 'Evidence outdated',
  insufficient: 'Insufficient evidence', not_shared: 'Evidence not shared', unavailable: 'Assessment unavailable',
}
export const assignmentStates: Record<Assignment['state'], string> = {
  open: 'Open', graded: 'Completed · server-graded', self_reported: 'Completed · self-reported', cancelled: 'Cancelled',
}
export const isAdmin = (role: Role) => role === 'owner' || role === 'admin'
export const orgApi = (org: string, resource = '') => 'organisations/' + encodeURIComponent(org) + '/' + resource
export const orgUrl = (org: string, section = '') => '/organisation/' + encodeURIComponent(org) + (section ? '/' + section : '')
export const dateLabel = (iso?: string | null) => iso
  ? new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeZone: iso.length === 10 ? 'UTC' : undefined }).format(new Date(iso))
  : '—'

const directoryEvent = 'stillskilled-organisation-directory'
export const refreshDirectory = () => window.dispatchEvent(new Event(directoryEvent))
export function watchDirectory(refresh: () => void) {
  window.addEventListener(directoryEvent, refresh)
  return () => window.removeEventListener(directoryEvent, refresh)
}

export async function exportReport(path: string, kind: string, signal: AbortSignal) {
  const { csrf_token } = await request<{ csrf_token: string }>('auth/csrf/', { signal })
  const response = await fetch('/api/v1/' + path, {
    method: 'POST', headers: { 'X-CSRFToken': csrf_token }, credentials: 'same-origin', cache: 'no-store', signal,
  })
  if (!response.ok) {
    const payload = await response.json().catch(() => null) as { detail?: string } | null
    throw new Error(payload?.detail ?? 'The report could not be exported. Check your access and filters.')
  }
  const blob = await response.blob()
  if (signal.aborted) return
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = 'stillskilled-' + kind + '.csv'
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
