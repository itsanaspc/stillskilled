export type RetentionRisk = 'low' | 'moderate' | 'high' | 'critical' | 'unknown'
export type EvidenceQuality = 'insufficient' | 'limited' | 'stronger'

export interface Recommendation {
  priority: number
  kind: 'initial' | 'reassess' | 'review' | 'practice'
  title: string
  reason: string
}

export interface RetentionRecommendation {
  user_skill: number
  catalogue_skill: number
  skill_name: string
  risk: RetentionRisk
  recommendation: Recommendation
}

export interface RetentionBaseline {
  result_id: number
  attempt_id: number
  scope: string
  title: string
  version: number
  difficulty: string
  grading_method: string
  grading_version: number
  measured_at: string
  score: number
  questions: number
  answered: number
}

export interface RetentionEstimate {
  user_skill: number
  catalogue_skill: number
  skill_name: string
  archived: boolean
  assessment_available: boolean
  last_assessed_at: string | null
  calculated_at: string
  algorithm: string
  configuration: number
  parameters: { half_life_days: number; low_threshold: number; moderate_threshold: number; high_threshold: number; min_coverage: number }
  index: number | null
  risk: RetentionRisk
  risk_reason: string
  quality: EvidenceQuality
  quality_reason: string
  observations: {
    comparable_attempts: number
    recent_comparable_attempts: number
    recent_span_days: number
    repeated_question_exposure: boolean
  }
  baseline: RetentionBaseline | null
  practice: { last_at: string | null; total_minutes: number; recent_sessions: number; recent_active_days: number }
  schedule: { status: 'scheduled' | 'disabled'; interval_days: number; recommended_for: string | null } | null
  recommendation: Recommendation | null
}

export interface RetentionSummary {
  active_count: number
  risk_counts: Record<RetentionRisk, number>
  recommendations: RetentionRecommendation[]
}

export interface RetentionHistory {
  calculation_day: string
  calculated_at: string
  configuration: number
  index: number | null
  risk: RetentionRisk
  quality: EvidenceQuality
  evidence_available: boolean
}

export interface RetentionForecast {
  current_index: number | null
  assumption: string
  points: { days: number; at: string; index: number }[]
  crossings: { threshold: number; date: string; already_below: boolean }[]
}
