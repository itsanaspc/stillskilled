import { Link, useParams } from 'react-router'
import { ClipboardCheck } from 'lucide-react'
import { PageHeader, Panel } from '../components/UI'
import { dateTimeLabel } from '../features/workspace/display'
import { QueryView } from '../features/workspace/WorkspaceUI'
import { useWorkspaceQuery } from '../hooks/useWorkspaceQuery'
import { assessmentPath } from '../services/assessmentApi'
import { recallaLink } from '../services/recallaApi'
import { RecallaLink } from '../features/recalla/RecallaContext'
import type { AssessmentFeedback, AssessmentResultDetail } from '../types/assessment'

function answerText(item: AssessmentFeedback) {
  if (item.answer === null || item.answer === '') return 'Unanswered'
  if (typeof item.answer === 'string') return item.answer
  const picks = Array.isArray(item.answer) ? item.answer : [item.answer]
  return item.options.filter((option) => picks.includes(option.id)).map((option) => option.content).join(', ')
}

export default function LiveAssessmentResult() {
  const { id = '' } = useParams()
  const query = useWorkspaceQuery<AssessmentResultDetail>(assessmentPath.result(id))
  const result = query.data
  const topics = [...new Set(result?.feedback.filter((item) => item.awarded_marks < item.marks).map((item) => item.practice_topic))]
  return <>
    <Link className="text-link" to="/assessments?tab=history">Assessment history</Link>
    <QueryView query={query}>
      {result && <>
        <PageHeader title="Assessment results" description={result.assessment.title + ' · ' + result.assessment.scope} />
        <RecallaLink className="button secondary" to={recallaLink('assessment', result.user_skill, { type: 'standard', id: Number(id) })}>Understand my results</RecallaLink>
        <Panel title="Server-graded score" className="result-summary" action={<ClipboardCheck size={24} />}>
          <strong>{result.percentage}%</strong>
          <p>{result.passed ? 'Passed' : 'Did not pass'} · {result.total_marks} of {result.maximum_marks} marks</p>
          <p className="priority-label">{result.assessment.difficulty} · Version {result.assessment.version} · {dateTimeLabel(result.completed_at)}</p>
          <p>Deterministic grading v{result.grading_version}. This result covers the topics in this assessment.</p>
        </Panel>
        <Panel title="Answer feedback"><ol className="feedback-list">{result.feedback.map((item) => <li key={item.id}>
          <div><strong className="assessment-prompt">{item.content}</strong>
            <p>Your response · {answerText(item)}</p>
            <p>{item.awarded_marks} of {item.marks} marks · {item.feedback}</p><p>{item.explanation}</p>
          </div>
        </li>)}</ol></Panel>
        <Panel title="Recommended practice topics">
          {topics.length ? <ul className="record-list">{topics.map((topic) => <li key={topic}>{topic}</li>)}</ul>
            : <p>All reviewed questions received full marks.</p>}
          <Link className="text-link" to={'/practice?skill=' + result.user_skill}>Open the Practice Centre</Link>
        </Panel>
      </>}
    </QueryView>
  </>
}
