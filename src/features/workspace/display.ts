import type { ActivityType, Level, PracticeWeek } from '../../types/workspace'

export const proficiencyLevels: Record<Level, string> = {
  1: 'Beginner', 2: 'Developing', 3: 'Intermediate', 4: 'Advanced', 5: 'Expert',
}
export const activityLabels: Record<ActivityType, string> = {
  exercise: 'Exercise', project: 'Project work', review: 'Review', course: 'Course or workshop', other: 'Other',
}

export function proficiencyLabel(level: Level | null) {
  return level === null ? 'Not reported' : proficiencyLevels[level]
}

export function formatMinutes(minutes: number) {
  if (minutes < 60) return minutes + ' min'
  const rest = minutes % 60
  return Math.floor(minutes / 60) + ' h' + (rest ? ' ' + rest + ' min' : '')
}

export function dateTimeLabel(timestamp: string | null) {
  return timestamp ? new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(timestamp)) : 'No practice recorded'
}

export function localDateTime(timestamp = new Date().toISOString()) {
  const date = new Date(timestamp)
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60_000)
  return local.toISOString().slice(0, 16)
}

export function chartWeeks(history: PracticeWeek[]) {
  const formatter = new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric', timeZone: 'UTC' })
  return history.map(({ week_of, minutes, sessions }) => ({
    date: formatter.format(new Date(week_of + 'T00:00:00Z')), minutes, sessions,
  }))
}
