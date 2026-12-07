export interface AccountProfile {
  id: string
  email: string
  first_name: string
  last_name: string
  job_title: string
  company: string
  bio: string
  date_joined: string
  last_login: string | null
  access_category: 'individual' | 'platform_administrator'
  account_status: 'active' | 'inactive'
}

export type ProfileUpdate = Pick<AccountProfile, 'first_name' | 'last_name' | 'job_title' | 'company' | 'bio'>
type Credentials = { email: string; password: string }
export type Registration = Credentials & Pick<AccountProfile, 'first_name' | 'last_name'>

export class ApiError extends Error {
  constructor(message: string, readonly status: number, readonly code?: string) {
    super(message)
  }
}

const errorFields = {
  email: 'Email',
  password: 'Password',
  first_name: 'First name',
  last_name: 'Last name',
  job_title: 'Job title',
  company: 'Company',
  bio: 'Bio',
} as const

function errorMessage(payload: Record<string, unknown>, status: number) {
  if (typeof payload.detail === 'string') return payload.detail
  for (const [field, label] of Object.entries(errorFields)) {
    const messages = payload[field]
    if (Array.isArray(messages) && messages.every((message) => typeof message === 'string')) {
      return label + ' — ' + messages.join(' ')
    }
  }
  return status >= 500 ? 'The account service is unavailable. Try again shortly.' : 'Check your information and try again.'
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers)
  headers.set('Accept', 'application/json')
  let response: Response
  try {
    response = await fetch('/api/v1/' + path, { ...init, headers, credentials: 'same-origin', cache: 'no-store' })
  } catch {
    throw new ApiError('The account service could not be reached. Try again shortly.', 0)
  }
  if (response.status === 204) return undefined as T

  const payload: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    const data = payload && typeof payload === 'object' ? payload as Record<string, unknown> : {}
    throw new ApiError(errorMessage(data, response.status), response.status, typeof data.code === 'string' ? data.code : undefined)
  }
  if (!payload || typeof payload !== 'object') throw new ApiError('The account service returned an unexpected response.', response.status)
  return payload as T
}

async function mutate<T>(path: string, method: 'POST' | 'PATCH', body?: object): Promise<T> {
  const { csrf_token } = await request<{ csrf_token: string }>('auth/csrf/')
  if (!csrf_token) throw new ApiError('The account service could not verify this request.', 0)
  return request<T>(path, {
    method,
    headers: { 'X-CSRFToken': csrf_token, 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
}

export function isSignedOut(error: unknown) {
  return error instanceof ApiError && error.code === 'not_authenticated'
}

export const authApi = {
  me: () => request<AccountProfile>('me/'),
  login: (credentials: Credentials) => mutate<AccountProfile>('auth/login/', 'POST', credentials),
  register: (registration: Registration) => mutate<AccountProfile>('auth/register/', 'POST', registration),
  logout: () => mutate<void>('auth/logout/', 'POST'),
  updateProfile: (profile: ProfileUpdate) => mutate<AccountProfile>('me/', 'PATCH', profile),
}
