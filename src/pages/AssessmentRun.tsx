import { useState, type FormEvent } from 'react'
import { CheckCircle2, ClipboardCheck, CircleX } from 'lucide-react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router'
import { DemoNote, FormError, PageHeader, Panel } from '../components/UI'
import { assessments } from '../data/assessments'
import { useDemo, useDemoAction } from '../hooks/useDemo'
import type { Assessment, Result } from '../types/domain'

function AssessmentFeedback({ quiz, result }: { quiz: Assessment; result: Result }) {
  const answers = result.answers ?? []
  return <>
    <PageHeader title="Assessment results" description={quiz.title + ' · Simulated assessment evidence'} />
    <Panel title="Your score" className="result-summary" action={<ClipboardCheck size={24} />}><strong>{result.score}%</strong><p>{quiz.questions.filter((item, index) => item.answer === answers[index]).length} of {quiz.questions.length} correct. This attempt has been saved in your local assessment history.</p></Panel>
    <Panel title="Answer feedback"><ol className="feedback-list">{quiz.questions.map((item, index) => {
      const correct = answers[index] === item.answer
      return <li key={item.prompt}>{correct ? <CheckCircle2 className="correct" size={20} /> : <CircleX className="incorrect" size={20} />}
        <div><strong>{item.prompt}</strong><p>Your answer: {item.options[answers[index]]}{!correct && ' · Correct answer: ' + item.options[item.answer]}</p><p>{item.explanation}</p></div>
      </li>
    })}</ol></Panel>
    <div className="page-actions"><Link className="button primary" to="/assessments/demo?tab=completed">View assessment history</Link><Link className="button secondary" to={'/assessments/demo/' + quiz.id}>Retake assessment</Link></div>
  </>
}

function AssessmentForm({ quiz }: { quiz: Assessment }) {
  const navigate = useNavigate()
  const [step, setStep] = useState(0)
  const [answers, setAnswers] = useState<number[]>([])
  const { run, error, pending } = useDemoAction()
  const question = quiz.questions[step]
  const last = step === quiz.questions.length - 1
  const answered = answers[step] !== undefined

  async function next(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!answered) return
    if (!last) { setStep(step + 1); return }
    const state = await run({ type: 'completeAssessment', id: quiz.id, answers })
    if (state) navigate('/assessments/demo/' + quiz.id + '?result=' + state.results[0].id, { replace: true })
  }

  return <>
    <PageHeader title={quiz.title} description={quiz.difficulty + ' · About ' + quiz.minutes + ' minutes · Untimed demo'} />
    <DemoNote>Each question has one answer. Review your choices and feedback after submitting.</DemoNote>
    <Panel title={'Question ' + (step + 1) + ' of ' + quiz.questions.length} className="quiz-run">
      <progress aria-label="Assessment progress" max={quiz.questions.length} value={step + 1} />
      <form onSubmit={next}>
        <fieldset key={step}><legend>{question.prompt}</legend>
          {question.options.map((option, index) => <label className={answers[step] === index ? 'answer selected' : 'answer'} key={option}>
            <input type="radio" name={'question-' + step} value={index} required checked={answers[step] === index}
              onChange={() => setAnswers((previous) => { const copy = [...previous]; copy[step] = index; return copy })} />
            {option}
          </label>)}
        </fieldset>
        <FormError error={error} />
        <div className="quiz-controls"><button type="button" className="button secondary" disabled={step === 0 || pending} onClick={() => setStep(step - 1)}>Previous</button>
          <button className="button primary" disabled={!answered || pending}>{last ? 'Submit assessment' : 'Next question'}</button></div>
      </form>
    </Panel>
  </>
}

export default function AssessmentRun() {
  const { id } = useParams()
  const [params] = useSearchParams()
  const { state } = useDemo()
  const quiz = assessments.find((item) => item.id === id)
  const tracked = quiz && state.skills.some((skill) => skill.id === quiz.skillId)
  const resultId = params.get('result')
  const result = state.results.find((item) => item.id === resultId && item.assessmentId === id && item.answers)
  let view
  if (!quiz || !tracked) {
    view = <><PageHeader title="Assessment unavailable" description="Choose another demo quiz or restore the browser-local examples in Settings." /><Link className="button secondary" to="/settings">Open Settings</Link></>
  } else if (resultId) {
    view = result ? <AssessmentFeedback quiz={quiz} result={result} /> : <PageHeader title="Result unavailable" description="This attempt has no saved answer feedback in your demo workspace." />
  } else {
    view = <AssessmentForm quiz={quiz} key={quiz.id} />
  }
  return <>
    <Link className="text-link back-link" to="/assessments/demo">All assessments</Link>
    {view}
  </>
}
