import type { DemoState, Risk, Skill } from '../../types/domain'
import { dateKey, daysBetween, formatDate, shiftDate } from '../../utils/dates'

export const risks: Risk[] = ['High', 'Moderate', 'Low']
export const riskColors: Record<Risk, string> = { High: 'var(--red)', Moderate: 'var(--amber)', Low: 'var(--green)' }
export const descendingDate = <T extends { date: string }>(a: T, b: T) => b.date.localeCompare(a.date)
export const average = (values: number[]) => values.length ? Math.round(values.reduce((sum, value) => sum + value, 0) / values.length) : null

export function skillSummary(skill: Skill, state: DemoState, date = dateKey()) {
  const practice = state.practice.filter((entry) => entry.skillId === skill.id && entry.date <= date).sort(descendingDate)[0]
  const result = state.results.filter((entry) => entry.skillId === skill.id && entry.date <= date).sort(descendingDate)[0]
  const age = practice ? daysBetween(practice.date, date) : null
  const risk: Risk | null = age === null ? null : age >= 28 ? 'High' : age >= 14 ? 'Moderate' : 'Low'
  return { skill, practice, result, risk }
}

export function summaries(state: DemoState) {
  return state.skills.map((skill) => skillSummary(skill, state))
}

export function trend(state: DemoState, weeks: number, selected?: Skill[]) {
  const skills = selected ?? state.skills
  return Array.from({ length: weeks }, (_, index) => {
    const end = shiftDate(-7 * (weeks - index - 1))
    const start = shiftDate(-6, end)
    const scores = skills.flatMap((skill) => {
      const score = skillSummary(skill, state, end).result?.score
      return score === undefined ? [] : [score]
    })
    const assessed = state.results.filter((entry) => entry.date >= start && entry.date <= end && skills.some((skill) => skill.id === entry.skillId))
    const practice = state.practice.filter((entry) => entry.date >= start && entry.date <= end && skills.some((skill) => skill.id === entry.skillId))
    return {
      date: formatDate(end, true), end, competency: average(scores), assessments: average(assessed.map((entry) => entry.score)),
      sessions: practice.length, minutes: practice.reduce((sum, item) => sum + item.minutes, 0),
    }
  })
}
