export interface AssessmentDefinition {
  id: number
  slug: string
  version: number
  skill_id: number
  scope: string
  title: string
  description: string
  difficulty: 'beginner' | 'intermediate' | 'advanced'
  duration_minutes: number
  passing_percentage: number
  question_count: number
  subject: string
  form_group: string
  topics: string[]
  learning_objectives: string[]
  user_skill: number | null
}

export type Answer = number | number[] | string | null
export interface AnswerRow { question_id: number; answer: Answer }

export interface AssessmentQuestion {
  id: number
  kind: 'single' | 'multiple' | 'boolean' | 'short' | 'code_reading' | 'debugging' | 'troubleshooting' | 'command' | 'scenario'
  content: string
  difficulty: AssessmentDefinition['difficulty']
  marks: number
  options: { id: number; content: string }[]
}

export interface AssessmentAttempt {
  id: number
  user_skill: number
  assessment: AssessmentDefinition
  status: 'in_progress' | 'completed' | 'expired'
  started_at: string
  expires_at: string
  server_time: string
  completed_at: string | null
  questions?: AssessmentQuestion[]
  responses?: AnswerRow[]
}

export interface AssessmentResult {
  id: number
  attempt_id: number
  user_skill: number
  assessment: AssessmentDefinition
  total_marks: number
  maximum_marks: number
  percentage: number
  passed: boolean
  grading_method: string
  grading_version: number
  completed_at: string
}

export interface AssessmentFeedback extends AssessmentQuestion {
  answer: Answer
  awarded_marks: number
  feedback: string
  explanation: string
  practice_topic: string
}

export interface AssessmentResultDetail extends AssessmentResult { feedback: AssessmentFeedback[] }

export interface AssessmentSchedule {
  user_skill: number
  interval_days: number
  status: 'scheduled' | 'disabled'
  recommended_for: string | null
  skill_id: number
  skill_name: string
  reason: 'completed' | 'preference'
}

export interface AssessmentDashboard {
  completed_count: number
  not_assessed_count: number
  recent_results: AssessmentResult[]
  upcoming: AssessmentSchedule[]
}

export interface AssessmentStatistics {
  completed: number
  passed: number
  recent: AssessmentResult[]
  by_skill: { user_skill: number; skill_name: string; completed: number; average: number }[]
}
