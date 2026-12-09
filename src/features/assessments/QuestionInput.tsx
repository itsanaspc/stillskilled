import type { Answer, AssessmentQuestion } from '../../types/assessment'

export function QuestionInput({ question, inputName, answer, onChange }: {
  question: Pick<AssessmentQuestion, 'kind' | 'options'>
  inputName: string
  answer: Answer
  onChange(answer: Answer): void
}) {
  if (question.kind === 'short') return <label>Short answer<input value={typeof answer === 'string' ? answer : ''} maxLength={300} onChange={(event) => onChange(event.target.value || null)} /></label>
  const multiple = question.kind === 'multiple'
  const selected = Array.isArray(answer) ? answer : []
  return <>{question.options.map((option) => <label key={option.id} className="answer">
    <input type={multiple ? 'checkbox' : 'radio'} name={inputName} checked={multiple ? selected.includes(option.id) : answer === option.id}
      onChange={(event) => {
        if (!multiple) { onChange(option.id); return }
        const next = event.target.checked ? [...selected, option.id] : selected.filter((value) => value !== option.id)
        onChange(next.length ? next : null)
      }} />{option.content}
  </label>)}</>
}
