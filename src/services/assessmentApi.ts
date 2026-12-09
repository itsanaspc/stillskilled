import type { AnswerRow, AssessmentAttempt, AssessmentResult, AssessmentSchedule } from '../types/assessment'
import { mutate, request } from './apiClient'
import { announceAssessmentActivity } from './assessmentActivity'

function query(path: string, fields: Record<string, string | number | undefined>) {
  const params = new URLSearchParams()
  Object.entries(fields).forEach(([key, value]) => { if (value !== '' && value !== undefined) params.set(key, String(value)) })
  return params.size ? path + '?' + params : path
}

export const assessmentPath = {
  catalogue: (filters: { skill?: string | number; difficulty?: string; subject?: string; topic?: string; page?: number } = {}) => query('assessments/', filters),
  detail: (id: number | string) => 'assessments/' + id + '/',
  attempt: (id: number | string) => 'me/assessment-attempts/' + id + '/',
  attempts: (filters: { status?: string; page?: number } = {}) => query('me/assessment-attempts/', filters),
  result: (id: number | string) => 'me/assessment-attempts/' + id + '/result/',
  history: (track: number) => 'me/skills/' + track + '/assessment-history/',
  schedule: (page: number) => query('me/assessment-schedule/', { page }),
  scheduleDetail: (track: string) => 'me/assessment-schedule/' + track + '/',
  stats: (track?: string) => query('me/assessment-stats/', { user_skill: track }),
}

export async function loadTimedAttempt(path: string, signal: AbortSignal) {
  const sent = performance.now()
  const attempt = await request<AssessmentAttempt>(path, { signal })
  const received = performance.now()
  return { ...attempt, clock: received, remaining: Date.parse(attempt.expires_at) - Date.parse(attempt.server_time) - (received - sent) / 2 }
}

export const assessmentApi = {
  start: async (id: number, track: number) => {
    const attempt = await mutate<AssessmentAttempt>(assessmentPath.detail(id) + 'start/', 'POST', { user_skill: track })
    announceAssessmentActivity(attempt.status === 'in_progress')
    return attempt
  },
  save: (id: number, responses: AnswerRow[]) => mutate<AssessmentAttempt>(assessmentPath.attempt(id) + 'responses/', 'PATCH', { responses }),
  submit: async (id: number, responses: AnswerRow[]) => {
    const result = await mutate<AssessmentResult>(assessmentPath.attempt(id) + 'submit/', 'POST', { responses })
    announceAssessmentActivity()
    return result
  },
  schedule: (track: number, interval_days: number, enabled: boolean) => mutate<AssessmentSchedule>('me/assessment-schedule/' + track + '/', 'PATCH', { interval_days, enabled }),
}
