const taglineLines = ['You learned it.', 'Can you still do it?'] as const

export const brandCopy = {
  name: 'StillSkilled',
  title: 'StillSkilled – Intelligent Skill Retention and Competency Management Platform',
  tagline: taglineLines.join(' '),
  taglineLines,
  secondaryTagline: 'Track. Assess. Retain. Improve.',
  description: 'StillSkilled is an intelligent competency management platform designed to help individuals and organisations track professional skills, evaluate proficiency, identify potential skill deterioration and recommend timely practice to maintain competency.',
  currentDescription: 'Track professional skills, log your practice, and document self-reported proficiency and competency evidence.',
} as const
