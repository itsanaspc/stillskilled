import type { CatalogueSkill, EvidenceInput, EvidenceRecord, Page, PracticeInput, PracticeRecord, SkillProfile, TrackedSkill } from '../types/workspace'
import { mutate, request } from './apiClient'

type Query = Record<string, string | number | undefined>
type CustomInput = { name: string; category: number; description: string }

function path(route: string, filters: Query = {}) {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) {
    if (value !== undefined && value !== '') query.set(key, String(value))
  }
  return route + (query.size ? '?' + query.toString() : '')
}

export const workspacePath = {
  categories: 'skill-categories/',
  catalogue: (filters: Query) => path('skills/', filters),
  portfolio: (filters: Query = {}) => path('me/skills/', filters),
  skill: (id: number | string) => 'me/skills/' + encodeURIComponent(id) + '/',
  evidence: (id: number | string, filters?: Query) => path('me/skills/' + encodeURIComponent(id) + '/evidence/', filters),
  practice: (filters: Query = {}) => path('me/practice-logs/', filters),
  practiceRecord: (id: number) => 'me/practice-logs/' + id + '/',
  practiceStats: (filters: Query = {}) => path('me/practice-logs/stats/', filters),
  dashboard: 'me/dashboard/',
}

export function getWorkspaceData<T>(route: string, signal: AbortSignal) {
  return request<T>(route, { signal })
}

export async function getAllWorkspacePages<T>(route: string, signal: AbortSignal): Promise<T[]> {
  const [base, filters] = route.split('?')
  const query = new URLSearchParams(filters)
  const records: T[] = []
  query.set('page_size', '100')
  for (let page = 1; ; page += 1) {
    query.set('page', String(page))
    const response = await getWorkspaceData<Page<T>>(base + '?' + query.toString(), signal)
    records.push(...response.results)
    if (!response.next) return records
  }
}

export const workspaceApi = {
  addSkill: (id: number) => mutate<TrackedSkill>(workspacePath.portfolio(), 'POST', { skill: id }),
  createCustom: (values: CustomInput) => mutate<TrackedSkill>('skills/custom/', 'POST', values),
  updateCustom: (id: number, values: Partial<CustomInput>) => mutate<CatalogueSkill>('skills/custom/' + id + '/', 'PATCH', values),
  editSkill: (id: number, values: SkillProfile) => mutate<TrackedSkill>(workspacePath.skill(id), 'PATCH', values),
  setArchived: (id: number, archived: boolean) => mutate<TrackedSkill>(workspacePath.skill(id) + (archived ? 'archive/' : 'restore/'), 'POST'),
  createPractice: (id: number, values: PracticeInput) => mutate<PracticeRecord>(workspacePath.practice(), 'POST', { ...values, user_skill: id }),
  updatePractice: (id: number, values: PracticeInput) => mutate<PracticeRecord>(workspacePath.practiceRecord(id), 'PATCH', values),
  deletePractice: (id: number) => mutate<void>(workspacePath.practiceRecord(id), 'DELETE'),
  addEvidence: (id: number, values: EvidenceInput) => mutate<EvidenceRecord>(workspacePath.evidence(id), 'POST', values),
}
