import { mutate, request } from './apiClient'
import { announceAssessmentActivity } from './assessmentActivity'
import type { Answer, AssessmentQuestion } from '../types/assessment'

export type AdaptiveStatus = 'in_progress' | 'completed' | 'expired' | 'incomplete' | 'insufficient_coverage'
export const adaptiveStatus: Record<AdaptiveStatus, string> = {
  in_progress: 'In progress',
  completed: 'Completed',
  expired: 'Expired',
  incomplete: 'Incomplete',
  insufficient_coverage: 'Insufficient coverage',
}

export interface AdaptiveSkill {
  user_skill: number
  skill_id: number
  skill_name: string
  available: boolean
  duration_minutes: number
  minimum: number
  maximum: number
  resume_attempt: number | null
}

export interface AdaptiveHistoryRow {
  id: number
  type: 'adaptive'
  user_skill: number
  skill_name: string
  started_at: string
  expires_at: string
  finished_at: string | null
  status: AdaptiveStatus
}

export type AdaptiveQuestion = Omit<AssessmentQuestion, 'id'> & { assignment: string; number: number }

export interface AdaptiveResult {
  answered: number
  assigned: number
  marks_awarded: number
  marks_available: number
  observed_percentage: string | null
  stop_reason: 'deadline' | 'ended_by_user' | 'pool_exhausted' | 'question_limit' | 'target_met'
  outcomes: Record<'correct' | 'partial' | 'incorrect', number>
  difficulty_distribution: Record<string, number>
  topic_coverage: { topic: string; assigned: number; answered: number; review_suggested: boolean }[]
  missing_required_topics: string[]
  duration_seconds: number
  limitations: string
}

export interface AdaptiveSession extends AdaptiveHistoryRow {
  server_time: string
  question: AdaptiveQuestion | null
  result: AdaptiveResult | null
  minimum: number
  maximum: number
  answered: number
}

const attempts = 'me/adaptive-attempts/'
export const adaptivePath = {
  availability: 'me/adaptive-availability/',
  history: (page: number, track = '') => attempts + '?page=' + page + (track ? '&user_skill=' + encodeURIComponent(track) : ''),
  detail: (id: string | number) => attempts + id + '/',
  run: (id: number) => '/assessments/adaptive/' + id,
}

export const adaptiveApi = {
  start: async (user_skill: number, request_id: string, difficulty: string) => {
    const session = await mutate<AdaptiveSession>(attempts, 'POST', { user_skill, request_id, ...(difficulty ? { difficulty } : {}) })
    announceAssessmentActivity(session.status === 'in_progress')
    return session
  },
  answer: async (id: number, assignment: string, answer: Answer) => {
    const session = await mutate<AdaptiveSession>(adaptivePath.detail(id) + 'answer/', 'POST', { assignment, answer })
    if (session.status !== 'in_progress') announceAssessmentActivity()
    return session
  },
  finish: async (id: number) => {
    const session = await mutate<AdaptiveSession>(adaptivePath.detail(id) + 'finish/', 'POST')
    announceAssessmentActivity()
    return session
  },
}

export type TimedAdaptiveSession = ReturnType<typeof withAdaptiveClock>
export function withAdaptiveClock(session: AdaptiveSession) {
  return {
    ...session,
    clock: performance.now(),
    remaining: Date.parse(session.expires_at) - Date.parse(session.server_time),
  }
}

export async function loadAdaptiveSession(path: string, signal: AbortSignal) {
  return withAdaptiveClock(await request<AdaptiveSession>(path, { signal }))
}
