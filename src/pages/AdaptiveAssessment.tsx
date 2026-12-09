import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useParams } from 'react-router'
import { Dialog, FormError, PageHeader, Panel } from '../components/UI'
import { QuestionInput } from '../features/assessments/QuestionInput'
import { QueryView, useWorkspaceMutation } from '../features/workspace/WorkspaceUI'
import { useWorkspaceQuery } from '../hooks/useWorkspaceQuery'
import { adaptiveApi, adaptivePath, adaptiveStatus, loadAdaptiveSession, withAdaptiveClock, type AdaptiveQuestion, type AdaptiveResult, type TimedAdaptiveSession } from '../services/adaptiveApi'
import type { Answer } from '../types/assessment'
import { recallaLink } from '../services/recallaApi'
import { RecallaLink } from '../features/recalla/RecallaContext'
import './adaptive-assessment.css'

const reasons: Record<AdaptiveResult['stop_reason'], string> = {
  deadline: 'Time ran out. This summary includes the responses you submitted before the deadline.',
  ended_by_user: 'You ended the assessment early. This summary reflects the questions assigned so far.',
  pool_exhausted: 'The question pool could no longer support the rest of this attempt.',
  question_limit: 'This attempt reached its question limit.',
  target_met: 'You reached the question target and covered all required topics.',
}

function timeLabel(seconds: number) {
  return Math.floor(seconds / 60) + ':' + String(seconds % 60).padStart(2, '0')
}

function AssessmentSummary({ attempt, result }: { attempt: TimedAdaptiveSession; result: AdaptiveResult }) {
  const review = result.topic_coverage.filter((topic) => topic.review_suggested)
  return <>
    <PageHeader title={attempt.skill_name + ' adaptive result'} description={adaptiveStatus[attempt.status] + ' · ' + reasons[result.stop_reason]} />
    <Panel title="Attempt summary">
      <dl className="adaptive-metrics">
        <div><dt>Questions answered</dt><dd>{result.answered} of {result.assigned}</dd></div>
        <div><dt>Marks</dt><dd>{result.marks_awarded} of {result.marks_available}</dd></div>
        <div><dt>Observed percentage</dt><dd>{result.observed_percentage === null ? '—' : Number(result.observed_percentage) + '%'}</dd></div>
        <div><dt>Duration</dt><dd>{timeLabel(result.duration_seconds)}</dd></div>
      </dl>
      <p>{result.outcomes.correct} correct · {result.outcomes.partial} partially correct · {result.outcomes.incorrect} incorrect</p>
      <p>Assigned difficulty · {Object.entries(result.difficulty_distribution).map(([level, count]) => level + ' ' + count).join(' · ')}</p>
      <p className="field-hint">{result.limitations}</p>
    </Panel>
    <Panel title="Topic coverage">
      <ul className="record-list">{result.topic_coverage.map((topic) => <li key={topic.topic}>
        <div><strong>{topic.topic}</strong><small>{topic.answered} answered · {topic.assigned} assigned</small></div>
        {topic.review_suggested && <span className="badge neutral">Review suggested</span>}
      </li>)}</ul>
      {result.missing_required_topics.length > 0 && <p>Required topics without a submitted response · {result.missing_required_topics.join(', ')}</p>}
    </Panel>
    <div className="adaptive-actions">
      {attempt.status === 'completed' && <RecallaLink className="button secondary" to={recallaLink('assessment', attempt.user_skill, { type: 'adaptive', id: attempt.id })}>Understand my results</RecallaLink>}
      <Link className="button primary" to="/learning">{review.length ? 'Find review and practice' : 'Open learning plan'}</Link>
      <Link className="button secondary" to="/assessments">Choose another assessment</Link>
      <Link className="button secondary" to="/assessments?tab=upcoming">Reassessment preferences</Link>
    </div>
  </>
}

function QuestionForm({ question, max, answered, disabled, submit, error }: {
  question: AdaptiveQuestion
  max: number
  answered: number
  disabled: boolean
  submit(answer: Answer): void
  error: string
}) {
  const [answer, setAnswer] = useState<Answer>(null)
  const prompt = useRef<HTMLLegendElement>(null)
  useEffect(() => { prompt.current?.focus() }, [])
  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (answer !== null && !disabled) submit(answer)
  }
  return <Panel title={'Question ' + question.number + ' of up to ' + max} className="quiz-run">
    <progress aria-label="Answers submitted" max={max} value={answered} />
    <form className="form-stack" onSubmit={onSubmit}>
      <fieldset disabled={disabled}>
        <legend ref={prompt} tabIndex={-1} className="assessment-prompt">{question.content}</legend>
        <p className="field-hint">{question.kind === 'multiple' ? 'Select all that apply. ' : ''}Submitted answers are final.</p>
        <QuestionInput question={question} inputName={question.assignment} answer={answer} onChange={setAnswer} />
      </fieldset>
      <FormError error={error} />
      <button className="button primary" disabled={disabled || answer === null || (typeof answer === 'string' && !answer.trim())}>
        Submit and continue
      </button>
    </form>
  </Panel>
}

function ActiveSession({ initial, reload }: { initial: TimedAdaptiveSession; reload(): void }) {
  const [updated, setUpdated] = useState<TimedAdaptiveSession>()
  const attempt = updated ?? initial
  const [confirm, setConfirm] = useState(false)
  const [clock, setClock] = useState(initial.clock)
  const mutation = useWorkspaceMutation()
  const seconds = Math.max(0, Math.ceil((attempt.remaining - Math.max(0, clock - attempt.clock)) / 1000))
  const active = attempt.status === 'in_progress'
  const expired = seconds === 0
  useEffect(() => {
    if (!active || expired) return
    const interval = window.setInterval(() => setClock(performance.now()), 250)
    return () => window.clearInterval(interval)
  }, [active, expired])
  const requestedExpiry = useRef(false)
  useEffect(() => {
    if (active && seconds === 0 && !requestedExpiry.current && !mutation.pending) {
      requestedExpiry.current = true
      reload()
    }
  }, [active, seconds, mutation.pending, reload])

  if (attempt.result) return <AssessmentSummary attempt={attempt} result={attempt.result} />
  function finish() {
    void mutation.run(() => adaptiveApi.finish(attempt.id), (data) => {
      setConfirm(false)
      setUpdated(withAdaptiveClock(data))
    })
  }
  return <>
    <PageHeader title={attempt.skill_name} description="Adaptive Assessment"
      action={<span className="badge neutral" role="timer" aria-label="Time remaining">{timeLabel(seconds)} remaining</span>} />
    {attempt.question && <QuestionForm key={attempt.question.assignment} question={attempt.question} max={attempt.maximum} answered={attempt.answered}
      disabled={mutation.pending || seconds === 0} error={mutation.error} submit={(answer) => {
        const assignment = attempt.question?.assignment
        if (assignment) void mutation.run(() => adaptiveApi.answer(attempt.id, assignment, answer), (data) => setUpdated(withAdaptiveClock(data)))
      }} />}
    {seconds > 0 ? <button className="button secondary compact" disabled={mutation.pending} onClick={() => setConfirm(true)}>End assessment early</button>
      : <button className="button secondary compact" onClick={reload}>Check deadline status</button>}
    {confirm && <Dialog title="End assessment early?" onClose={() => { if (!mutation.pending) setConfirm(false) }}>
      <p>{attempt.answered} answers submitted. Ending now saves an incomplete result.</p>
      <div className="dialog-actions">
        <button className="button secondary" disabled={mutation.pending} onClick={() => setConfirm(false)}>Keep working</button>
        <button className="button primary" disabled={mutation.pending} onClick={finish}>End and view result</button>
      </div>
      <FormError error={mutation.error} />
    </Dialog>}
  </>
}

export default function AdaptiveAssessment() {
  const { id = '' } = useParams()
  const query = useWorkspaceQuery(adaptivePath.detail(id), loadAdaptiveSession)
  const attempt = query.data
  return <div className="adaptive-workspace">
    <Link className="text-link" to="/assessments?tab=history&mode=adaptive">Adaptive assessment history</Link>
    <QueryView query={query}>
      {attempt?.result ? <AssessmentSummary attempt={attempt} result={attempt.result} />
        : attempt && <ActiveSession key={attempt.clock} initial={attempt} reload={query.reload} />}
    </QueryView>
  </div>
}
