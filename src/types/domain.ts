export const categories = ['Programming', 'Infrastructure', 'Security', 'Data', 'Developer tools'] as const
export type Category = typeof categories[number]
export type Risk = 'Low' | 'Moderate' | 'High'
export type Theme = 'light' | 'dark' | 'system'
export type Difficulty = 'Foundation' | 'Intermediate' | 'Advanced'
export type Evidence = 'Simulated' | 'Self-reported' | 'Verified'
export interface Skill { id: string; name: string; category: Category }
export interface Practice {
  id: string
  skillId: string
  date: string
  minutes: number
  exercise?: string
  source: 'Simulated' | 'Self-reported'
}
export interface Result {
  id: string
  skillId: string
  assessmentId: string
  title: string
  date: string
  score: number
  answers?: number[]
}
export interface Question {
  prompt: string
  options: string[]
  answer: number
  explanation: string
}
export interface Assessment {
  id: string
  skillId: string
  title: string
  difficulty: Difficulty
  minutes: number
  questions: Question[]
}
export interface Certification {
  id: string
  name: string
  issuer: string
  earned: string
  expires?: string
  source: 'Simulated' | 'Self-reported'
}
export interface Preferences {
  alias: string
  theme: Theme
  reminders: boolean
  weeklySummary: boolean
  showActivity: boolean
}
export interface DemoState {
  version: 1
  skills: Skill[]
  practice: Practice[]
  results: Result[]
  scheduled: { assessmentId: string; date: string }[]
  certifications: Certification[]
  preferences: Preferences
}
