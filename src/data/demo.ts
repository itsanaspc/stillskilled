import type { DemoState, Skill } from '../types/domain'
import { shiftDate } from '../utils/dates'

export const sampleSkills: Skill[] = [
  { id: 'python', name: 'Python', category: 'Programming' },
  { id: 'linux', name: 'Linux', category: 'Infrastructure' },
  { id: 'sql', name: 'SQL', category: 'Data' },
  { id: 'networking', name: 'Networking', category: 'Infrastructure' },
  { id: 'pentest', name: 'Penetration testing', category: 'Security' },
  { id: 'git', name: 'Git', category: 'Developer tools' },
  { id: 'javascript', name: 'JavaScript', category: 'Programming' },
  { id: 'cloud', name: 'Cloud computing', category: 'Infrastructure' },
  { id: 'incident', name: 'Incident response', category: 'Security' },
  { id: 'data', name: 'Data analysis', category: 'Data' },
]

export const exercises: Record<string, { title: string; description: string; minutes: number }> = {
  python: { title: 'Refactor a data-cleaning script', description: 'Extract parsing and validation into functions and check an empty-input case.', minutes: 20 },
  linux: { title: 'Review Linux file permissions', description: 'Describe the owner, group and other permissions on a set of sample files.', minutes: 15 },
  sql: { title: 'Refresh SQL joins', description: 'Compare inner and left joins on a sample employee and department dataset.', minutes: 15 },
  networking: { title: 'Map a request through a network', description: 'Sketch how DNS, routing and transport contribute to loading a webpage.', minutes: 15 },
  pentest: { title: 'Review a security assessment scope', description: 'Identify approval, reporting and evidence-handling requirements in a fictional brief.', minutes: 25 },
  git: { title: 'Prepare a clean Git commit', description: 'Use a scratch repository to stage related changes and review its diff before committing.', minutes: 10 },
  javascript: { title: 'Transform a dataset with JavaScript', description: 'Filter a sample list by category and map the remaining records to labels.', minutes: 15 },
  cloud: { title: 'Review cloud responsibility boundaries', description: 'Identify which responsibilities belong to a provider and which belong to its customers.', minutes: 20 },
  incident: { title: 'Review an incident handover', description: 'Summarise confirmed impact, open questions and ownership in a fictional incident.', minutes: 20 },
  data: { title: 'Review a sample data quality report', description: 'Explain the effects of missing values, duplicates and inconsistent units.', minutes: 15 },
}

const practiceAges = [1, 12, 22, 34, 46, 2, 7, 25, 39, 8]
const scores = [92, 83, 86, 74, 69, 95, 87, 79, 76, 81]
const assessmentIds = ['python-core', 'linux-seed', 'sql-core', 'networking-seed', 'pentest-seed', 'git-core', 'javascript-seed', 'cloud-seed', 'incident-core', 'data-seed']

export function createDemo(): DemoState {
  return {
    version: 1,
    skills: sampleSkills,
    practice: sampleSkills.flatMap((skill, index) => [practiceAges[index], practiceAges[index] + 9, practiceAges[index] + 18].map((age, sequence) => ({
      id: 'practice-' + skill.id + '-' + sequence, skillId: skill.id, date: shiftDate(-age),
      minutes: 10 + (index % 4) * 5, exercise: exercises[skill.id].title, source: 'Simulated' as const,
    }))),
    results: sampleSkills.flatMap((skill, index) => [1, 2, 3, 4, 5, 6, 7].map((week) => ({
      id: 'result-' + skill.id + '-' + week, skillId: skill.id, assessmentId: assessmentIds[index],
      title: skill.name + ' competency check', date: shiftDate(-((week - 1) * 7 + index % 4)),
      score: scores[index] - [0, 3, 1, 7, 5, 10, 13][week - 1] - (week === 1 ? 0 : index % 3),
    }))),
    scheduled: [{ assessmentId: 'sql-core', date: shiftDate(3) }, { assessmentId: 'incident-core', date: shiftDate(8) }],
    certifications: [{ id: 'cert-demo', name: 'Linux Essentials', issuer: 'Sample training provider', earned: shiftDate(-150), expires: shiftDate(215), source: 'Simulated' }],
    preferences: { alias: 'Alex Morgan', theme: 'light', reminders: true, weeklySummary: false, showActivity: true },
  }
}

export const teamMatrix = [
  { name: 'Platform Engineering', size: 8, scores: [88, 92, 84, 73, 86] },
  { name: 'Security Operations', size: 6, scores: [76, 86, 70, 94, 79] },
  { name: 'Data & Insights', size: 5, scores: [91, 72, 96, 62, 88] },
  { name: 'Product Engineering', size: 9, scores: [84, 78, 86, 68, 92] },
]
