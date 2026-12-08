import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { Dialog, Empty, FormError, PageHeader, Panel } from '../components/UI'
import { QueryView, useWorkspaceMutation } from '../features/workspace/WorkspaceUI'
import { useWorkspaceQuery } from '../hooks/useWorkspaceQuery'
import { assessmentApi, assessmentPath, loadTimedAttempt } from '../services/assessmentApi'
import type { Answer, AssessmentQuestion } from '../types/assessment'

type TimedAttempt = Awaited<ReturnType<typeof loadTimedAttempt>>

function QuestionInput({ question, answer, onChange }: { question: AssessmentQuestion; answer: Answer; onChange(answer: Answer): void }) {
  if (question.kind === 'short') return <label>Short answer<input value={typeof answer === 'string' ? answer : ''} maxLength={300} onChange={(event) => onChange(event.target.value || null)} /></label>
  const multiple = question.kind === 'multiple'
  const selected = Array.isArray(answer) ? answer : []
  return <>{question.options.map((option) => <label key={option.id} className="answer">
    <input type={multiple ? 'checkbox' : 'radio'} name={'question-' + question.id} checked={multiple ? selected.includes(option.id) : answer === option.id}
      onChange={(event) => {
        if (!multiple) { onChange(option.id); return }
        const next = event.target.checked ? [...selected, option.id] : selected.filter((value) => value !== option.id)
        onChange(next.length ? next : null)
      }} />{option.content}
  </label>)}</>
}

function ActiveAttempt({ attempt, reload }: { attempt: TimedAttempt; reload(): void }) {
  const navigate = useNavigate()
  const mutation = useWorkspaceMutation()
  const [step, setStep] = useState(0)
  const [saved, setSaved] = useState<Record<number, Answer>>(() => Object.fromEntries((attempt.responses ?? []).map((row) => [row.question_id, row.answer])))
  const [changes, setChanges] = useState<Record<number, Answer>>({})
  const [confirm, setConfirm] = useState(false)
  const [clock, setClock] = useState(attempt.clock)
  const [notice, setNotice] = useState('')
  const questions = attempt.questions ?? []
  const current = questions[step]
  const seconds = Math.max(0, Math.ceil((attempt.remaining - (clock - attempt.clock)) / 1000))
  const responses = Object.entries(changes).map(([id, answer]) => ({ question_id: Number(id), answer }))
  const count = Object.values({ ...saved, ...changes }).filter((answer) => answer !== null).length

  useEffect(() => {
    const interval = window.setInterval(() => setClock(performance.now()), 250)
    return () => window.clearInterval(interval)
  }, [])

  function save(next?: number) {
    if (!responses.length) { if (next !== undefined) setStep(next); return }
    void mutation.run(() => assessmentApi.save(attempt.id, responses), () => {
      setSaved((previous) => ({ ...previous, ...changes }))
      setChanges({})
      setNotice('Responses saved.')
      if (next !== undefined) setStep(next)
    })
  }

  if (!seconds || !current) return <Panel title="Attempt expired" description="The time limit has ended.">
    <button className="button secondary" onClick={reload}>Check attempt status</button>
  </Panel>

  return <>
    <PageHeader title={attempt.assessment.title} description={attempt.assessment.scope + ' · Version ' + attempt.assessment.version}
      action={<span className="badge neutral" role="timer" aria-label="Time remaining">{Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, '0')} remaining</span>} />
    <Panel title={'Question ' + (step + 1) + ' of ' + questions.length} className="quiz-run">
      <progress aria-label="Answers completed" max={questions.length} value={count} />
      <fieldset disabled={mutation.pending}>
        <legend className="assessment-prompt">{current.content}</legend>
        <p className="field-hint">{current.marks} {current.marks === 1 ? 'mark' : 'marks'}{current.kind === 'multiple' ? ' · Select all that apply' : ''}</p>
        <QuestionInput key={current.id} question={current} answer={current.id in changes ? changes[current.id] : saved[current.id] ?? null}
          onChange={(answer) => { setChanges((values) => ({ ...values, [current.id]: answer })); setNotice('') }} />
      </fieldset>
      <FormError error={mutation.error} />
      {notice && <p role="status" className="success-note">{notice}</p>}
      <div className="quiz-controls">
        <button className="button secondary" disabled={step === 0 || mutation.pending} onClick={() => save(step - 1)}>Previous</button>
        <button className="button secondary" disabled={!responses.length || mutation.pending} onClick={() => save()}>Save answer</button>
        {step < questions.length - 1
          ? <button className="button primary" disabled={mutation.pending} onClick={() => save(step + 1)}>Next question</button>
          : <button className="button primary" disabled={mutation.pending} onClick={() => setConfirm(true)}>Submit assessment</button>}
      </div>
    </Panel>
    {confirm && <Dialog title="Submit assessment?" onClose={() => { if (!mutation.pending) setConfirm(false) }}>
      <p>{count} of {questions.length} questions answered. Submission finishes the attempt and grades your responses.</p>
      <FormError error={mutation.error} />
      <div className="dialog-actions">
        <button className="button secondary" disabled={mutation.pending} onClick={() => setConfirm(false)}>Keep working</button>
        <button className="button primary" disabled={mutation.pending} onClick={() => void mutation.run(
          () => assessmentApi.submit(attempt.id, responses), () => navigate('/assessments/attempts/' + attempt.id + '/result', { replace: true }),
        )}>Confirm submission</button>
      </div>
    </Dialog>}
  </>
}

export default function LiveAssessmentRun() {
  const { id = '' } = useParams()
  const query = useWorkspaceQuery(assessmentPath.attempt(id), loadTimedAttempt)
  const attempt = query.data
  return <>
    <Link className="text-link" to="/assessments?tab=history">Assessment history</Link>
    <QueryView query={query}>
      {attempt?.status === 'in_progress' && <ActiveAttempt key={attempt.id} attempt={attempt} reload={query.reload} />}
      {attempt?.status === 'expired' && <Empty title="Attempt expired"><Link to="/assessments" className="text-link">Choose another assessment</Link></Empty>}
      {attempt?.status === 'completed' && <Link className="button primary" to={'/assessments/attempts/' + attempt.id + '/result'}>View result</Link>}
    </QueryView>
  </>
}
