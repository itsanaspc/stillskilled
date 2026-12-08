import { Link, useNavigate, useParams } from 'react-router'
import { FormError, PageHeader, Panel } from '../components/UI'
import { QueryView, useWorkspaceMutation } from '../features/workspace/WorkspaceUI'
import { useWorkspaceQuery } from '../hooks/useWorkspaceQuery'
import { assessmentApi, assessmentPath } from '../services/assessmentApi'
import type { AssessmentDefinition } from '../types/assessment'

export default function LiveAssessment() {
  const { id = '' } = useParams()
  const navigate = useNavigate()
  const query = useWorkspaceQuery<AssessmentDefinition>(assessmentPath.detail(id))
  const request = useWorkspaceMutation()
  const assessment = query.data
  return <>
    <Link className="text-link" to="/assessments">All assessments</Link>
    <QueryView query={query}>
      {assessment && <>
        <PageHeader title={assessment.title} description={assessment.description} />
        <Panel title="Attempt details" description={assessment.scope + ' · Version ' + assessment.version}>
          <p className="priority-label">{assessment.difficulty} · {assessment.duration_minutes} min · {assessment.question_count} questions</p>
          {assessment.learning_objectives.length > 0 && <><h3>Learning objectives</h3><ul>
            {assessment.learning_objectives.map((objective) => <li key={objective}>{objective}</li>)}
          </ul></>}
          {assessment.form_group && <p>This form shares learning objectives with another form. Their scores have not been validated as interchangeable.</p>}
          <p>Passing threshold {assessment.passing_percentage}%. The timer runs while you are away. Submit before it expires.</p>
          <FormError error={request.error} />
          <div className="dialog-actions">
            {assessment.user_skill ? <button type="button" disabled={request.pending} className="button primary" onClick={() => {
              if (assessment.user_skill) void request.run(() => assessmentApi.start(assessment.id, assessment.user_skill!), (attempt) => navigate('/assessments/attempts/' + attempt.id))
            }}>Start assessment</button> : <Link className="button primary" to="/skills">Track this skill to start</Link>}
          </div>
        </Panel>
      </>}
    </QueryView>
  </>
}
