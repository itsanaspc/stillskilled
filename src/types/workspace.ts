import type { AssessmentDashboard, AssessmentResult } from './assessment'

export interface Page<T> {
  results: T[]
  count: number
  next: string | null
  previous: string | null
}

export interface Category {
  id: number
  name: string
  slug: string
  description: string
  is_active: boolean
}

export interface CatalogueSkill {
  id: number
  name: string
  description: string
  category: Category
  source: 'system' | 'private'
  is_active: boolean
}

export type Priority = 'low' | 'normal' | 'high'
export type Level = 1 | 2 | 3 | 4 | 5

export interface SkillProfile {
  proficiency: Level | null
  priority: Priority
  objective: string
  notes: string
}

export interface TrackedSkill extends SkillProfile {
  id: number
  skill: CatalogueSkill
  is_archived: boolean
  added_at: string
  updated_at: string
  last_practised_at: string | null
  days_since_practice: number | null
  practice_minutes: number
  practice_sessions: number
  has_assessment_evidence: boolean
}

export type ActivityType = 'exercise' | 'project' | 'review' | 'course' | 'other'
export interface PracticeInput {
  practised_at: string
  duration_minutes: number
  activity_type: ActivityType
  notes: string
  difficulty: Level | null
  confidence: Level | null
}

export interface PracticeRecord extends PracticeInput {
  id: number
  user_skill: number
  skill_name: string
}

export interface EvidenceInput {
  value: Level
  measured_at: string
  notes: string
}

export interface EvidenceRecord {
  id: number
  source: 'self_reported' | 'assessment'
  value: number
  measured_at: string
  notes: string
  assessment: AssessmentResult | null
}

export interface PracticeStats {
  total_minutes: number
  session_count: number
  last_practised_at: string | null
  days_since_practice: number | null
  weekly_minutes: number
  weekly_sessions: number
  monthly_minutes: number
}

export interface PracticeWeek {
  week_of: string
  minutes: number
  sessions: number
}

export interface PracticeSummary {
  practice: PracticeStats
  practice_activity: PracticeWeek[]
}

export interface WorkspaceDashboard extends PracticeSummary {
  assessments: AssessmentDashboard
  active_count: number
  archived_count: number
  no_practice_count: number
  no_practice_skills: { id: number; skill__name: string }[]
  recent_skills: { id: number; name: string; last_practised_at: string; is_archived: boolean }[]
  proficiency_distribution: { level: Level | null; count: number }[]
  has_assessment_evidence: boolean
}
