import { brandCopy } from '../config/brandCopy'

export class ApiError extends Error {
  constructor(message: string, readonly status: number, readonly code?: string) { super(message) }
}

const fieldLabels: Record<string, string> = {
  first_name: 'First name', last_name: 'Last name', job_title: 'Job title', practised_at: 'Practice date',
  duration_minutes: 'Duration', activity_type: 'Activity', measured_at: 'Measurement date', user_skill: 'Tracked skill',
  from_date: 'Start date', to_date: 'End date', non_field_errors: 'Request',
}

function errorMessage(payload: Record<string, unknown>, status: number) {
  if (typeof payload.detail === 'string') return payload.detail
  for (const [field, messages] of Object.entries(payload)) {
    if (Array.isArray(messages) && messages.every((message) => typeof message === 'string')) {
      const label = fieldLabels[field] ?? field.charAt(0).toUpperCase() + field.slice(1).replaceAll('_', ' ')
      return label + ' — ' + messages.join(' ')
    }
  }
  return status >= 500 ? brandCopy.name + ' is unavailable. Try again shortly.' : 'Check your information and try again.'
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers)
  headers.set('Accept', 'application/json')
  let response: Response
  try {
    response = await fetch('/api/v1/' + path, { ...init, headers, credentials: 'same-origin', cache: 'no-store' })
  } catch (error) {
    if (init?.signal?.aborted) throw error
    throw new ApiError(brandCopy.name + ' could not be reached. Try again shortly.', 0)
  }
  if (response.status === 204) return undefined as T
  const payload: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    const data = payload && typeof payload === 'object' ? payload as Record<string, unknown> : {}
    throw new ApiError(errorMessage(data, response.status), response.status, typeof data.code === 'string' ? data.code : undefined)
  }
  if (!payload || typeof payload !== 'object') throw new ApiError(brandCopy.name + ' returned an unexpected response.', response.status)
  return payload as T
}

export async function mutate<T>(path: string, method: 'POST' | 'PATCH' | 'DELETE', body?: object, signal?: AbortSignal): Promise<T> {
  const { csrf_token } = await request<{ csrf_token: string }>('auth/csrf/', { signal })
  if (!csrf_token) throw new ApiError(brandCopy.name + ' could not verify this request.', 0)
  return request<T>(path, {
    method, signal,
    headers: { 'X-CSRFToken': csrf_token, 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
}

export const describeError = (failure: unknown) => failure instanceof Error ? failure.message : 'The request could not be completed.'
