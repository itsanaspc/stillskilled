import { createDemo } from '../data/demo'
import { assessments } from '../data/assessments'
import type { Certification, DemoState, Preferences } from '../types/domain'
import { dateKey } from '../utils/dates'

const validDate = (value: string) => /^\d{4}-\d{2}-\d{2}$/.test(value) && Number.isFinite(Date.parse(value)) && new Date(value).toISOString().slice(0, 10) === value
const id = () => globalThis.crypto.randomUUID()

export type DemoAction =
  | { type: 'completeAssessment'; id: string; answers: number[] }
  | { type: 'scheduleAssessment'; id: string; date: string }
  | { type: 'preferences'; preferences: Partial<Preferences> }
  | { type: 'addCertification'; certification: Omit<Certification, 'id' | 'source'> }
  | { type: 'removeCertification'; id: string }
  | { type: 'reset' }

export interface DemoService {
  load(): Promise<DemoState>
  execute(action: DemoAction): Promise<DemoState>
}

function read(storageKey: string): DemoState {
  const saved = localStorage.getItem(storageKey)
  if (!saved) return createDemo()
  const state: DemoState = JSON.parse(saved)
  if (state?.version !== 1 || !Array.isArray(state.skills) || !Array.isArray(state.practice) ||
      !Array.isArray(state.results) || !Array.isArray(state.scheduled) ||
      !Array.isArray(state.certifications) || !state.preferences) {
    throw new Error('Demo data could not be read. Reset to restore the sample workspace.')
  }
  return state
}

function update(state: DemoState, action: DemoAction): DemoState {
  switch (action.type) {
    case 'reset':
      return createDemo()
    case 'completeAssessment': {
      const quiz = assessments.find((item) => item.id === action.id)
      if (!quiz || !state.skills.some((skill) => skill.id === quiz.skillId)) throw new Error('Track the skill before completing its assessment.')
      if (action.answers.length !== quiz.questions.length || quiz.questions.some((question, index) => !Number.isInteger(action.answers[index]) || action.answers[index] < 0 || action.answers[index] >= question.options.length)) throw new Error('Answer every question to submit your assessment.')
      const correct = quiz.questions.filter((question, index) => question.answer === action.answers[index]).length
      const result = {
        id: id(), skillId: quiz.skillId, assessmentId: quiz.id, title: quiz.title, date: dateKey(),
        score: Math.round(correct / quiz.questions.length * 100), answers: [...action.answers],
      }
      return { ...state, results: [result, ...state.results], scheduled: state.scheduled.filter((entry) => entry.assessmentId !== quiz.id) }
    }
    case 'scheduleAssessment': {
      const quiz = assessments.find((item) => item.id === action.id)
      if (!quiz || !state.skills.some((skill) => skill.id === quiz.skillId) || !validDate(action.date) || action.date < dateKey()) throw new Error('Choose a valid assessment date for a tracked skill.')
      return { ...state, scheduled: [...state.scheduled.filter((entry) => entry.assessmentId !== action.id), { assessmentId: action.id, date: action.date }] }
    }
    case 'preferences':
      return { ...state, preferences: { ...state.preferences, ...action.preferences } }
    case 'addCertification': {
      const { name, issuer, earned, expires } = action.certification
      if (!name.trim() || !issuer.trim() || !validDate(earned) || earned > dateKey() || (expires && (!validDate(expires) || expires < earned))) throw new Error('Enter a certification name, issuer, and valid dates.')
      return { ...state, certifications: [...state.certifications, { name: name.trim(), issuer: issuer.trim(), earned, expires, id: id(), source: 'Self-reported' }] }
    }
    case 'removeCertification':
      return { ...state, certifications: state.certifications.filter((entry) => entry.id !== action.id) }
  }
}

export function createDemoService(accountId: string): DemoService {
  const storageKey = 'skillexpiry.demo.v2.' + accountId
  return {
    async load() {
      const state = read(storageKey)
      localStorage.setItem(storageKey, JSON.stringify(state))
      return state
    },
    async execute(action) {
      const next = action.type === 'reset' ? createDemo() : update(read(storageKey), action)
      localStorage.setItem(storageKey, JSON.stringify(next))
      return next
    },
  }
}
