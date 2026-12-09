export type Goal = { user_skill: number; objective: string; target_date: string | null }
export type Preferences = {
  enabled: boolean; daily_minutes: number; days: number[]; timezone: string; practice_minutes: number;
  max_activities: number; difficulty: string; formats: string[]; goals: Goal[]; today: string;
}
export type Recommendation = {
  key: string; user_skill: number; skill: string; topic: string; title: string; type: string; format: string;
  minutes: number; priority: number; difficulty: string; objective: string; reasons: string[];
  source: string; limitations: string; assessment?: number; instructions?: string; completion?: string;
  resource?: number; provider?: string; description?: string; url?: string; due?: string;
  adaptive_observation?: { attempt: number };
}
export type LearningItem = {
  id: number; date: string; state: string; recommendation: Recommendation;
  available: boolean;
  actual_minutes: number | null; started_at: string | null; completed_at: string | null;
}
export type Plan = { id: number; date: string; budget: number; items: LearningItem[] }
export type Week = { today: string; dates: string[]; days: number[]; results: Plan[] }
export type Progress = {
  days: { date: string; planned: number; completed: number; reported_minutes: number }[];
  planned: number; completed: number; reported_minutes: number;
  skills: { user_skill: number; skill: string; planned: number; completed: number }[];
  history: { id: number; title: string; completed_at: string }[];
}
export type TopicEvidence = {
  user_skill: number; skill: string; status: string;
  topics: {
    topic_id: string; topic: string; difficulty: string; status: string; limitations: string;
    achieved_marks: number; available_marks: number; assessed_at: string; question_count: number;
    answered_count: number; objectives: string[]; assessment_version: number; assessment_version_number: number;
  }[];
}
