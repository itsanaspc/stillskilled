import { ApiError, mutate, request } from './apiClient'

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
  email_verified: boolean
}

export type ProfileUpdate = Pick<AccountProfile, 'first_name' | 'last_name' | 'job_title' | 'company' | 'bio'>
type Credentials = { email: string; password: string }
export type Registration = Credentials & Pick<AccountProfile, 'first_name' | 'last_name'>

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
