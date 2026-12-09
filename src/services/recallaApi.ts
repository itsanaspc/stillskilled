import { ApiError, mutate } from './apiClient'
import { announceAssessmentActivity } from './assessmentActivity'

export type Provider = 'gemini' | 'groq' | 'ollama'
export type CloudProvider = Exclude<Provider, 'ollama'>
export const providerNames: Record<Provider, string> = { gemini: 'Google Gemini', groq: 'Groq', ollama: 'Ollama' }
export type Intent = 'recall' | 'progress' | 'plan' | 'challenge' | 'explain' | 'review' | 'assessment'
export type AssessmentReference = { type: 'standard' | 'adaptive'; id: number }

export type RecallaStatus = {
  enabled: boolean
  assessment_active: boolean
  configured_providers: { name: Provider; mode: 'cloud' | 'local'; cooldown: boolean }[]
  max_input_chars: number
  mode: 'cloud' | 'local' | 'hybrid' | 'rules'
}

export type Privacy = { cloud_providers: CloudProvider[]; disclosure_version: number }
export type Conversation = { id: string; title: string; created_at: string; updated_at: string }
export type Reference = { label: string; href: string; external: boolean }
export type Reply = {
  text: string
  mode: 'cloud' | 'local' | 'rules'
  provider: Provider | null
  fallback_reason?: string
  facts: { kind: string; text: string }[]
  references: Reference[]
  exercise?: string
  explanation?: string
}

export type Turn = {
  id: string
  request_id: string
  status: 'pending' | 'ready' | 'failed'
  text: string
  intent: Intent
  personal_context: boolean
  user_skill: number | null
  reply: Reply | null
  created_at: string
  answered_at: string | null
}

export type Message = {
  request_id: string
  text: string
  intent: Intent
  personal_context: boolean
  user_skill: number | null
  assessment: AssessmentReference | null
}

const base = 'me/recalla/'
const chats = base + 'conversations/'
const chatPath = (id: string) => chats + encodeURIComponent(id) + '/'

export const recallaPath = {
  status: base + 'status/',
  privacy: base + 'preferences/',
  chats: (page = 1) => chats + '?page=' + page,
  chat: chatPath,
  messages: (id: string, page = 1) => chatPath(id) + 'messages/?page=' + page,
}

async function tutor(path: string, body: object, signal?: AbortSignal) {
  try {
    return await mutate<Turn>(path, 'POST', body, signal)
  } catch (error) {
    if (error instanceof ApiError && error.code === 'assessment_active') announceAssessmentActivity(true)
    throw error
  }
}

export const recallaApi = {
  create: (signal?: AbortSignal) => mutate<Conversation>(chats, 'POST', {}, signal),
  rename: (id: string, title: string) => mutate<Conversation>(chatPath(id), 'PATCH', { title }),
  remove: (id: string) => mutate<void>(chatPath(id), 'DELETE'),
  privacy: (cloud_providers: CloudProvider[]) => mutate<Privacy>(recallaPath.privacy, 'PATCH', { cloud_providers }),
  send: (id: string, message: Message, signal?: AbortSignal) => tutor(chatPath(id) + 'messages/', message, signal),
  retry: (id: string, turn_id: string, signal?: AbortSignal) => tutor(chatPath(id) + 'retry/', { turn_id }, signal),
  reveal: (id: string, turn: string) =>
    tutor(chatPath(id) + 'messages/' + encodeURIComponent(turn) + '/reveal/', { attempted: true }),
}

export function recallaLink(intent: Intent, userSkill?: number, assessment?: AssessmentReference) {
  const params = new URLSearchParams({ intent })
  if (userSkill) params.set('skill', String(userSkill))
  if (assessment) {
    params.set('resultType', assessment.type)
    params.set('result', String(assessment.id))
  }
  return '/recalla?' + params
}
