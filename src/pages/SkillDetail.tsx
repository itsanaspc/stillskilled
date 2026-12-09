import { useState } from 'react'
import { Activity, Archive, ArchiveRestore, Clock3, Pencil, Target } from 'lucide-react'
import { Link, useParams } from 'react-router'
import { Metric, PageHeader, Panel } from '../components/UI'
import { EvidencePanel } from '../features/skills/EvidencePanel'
import { AssessmentHistory } from '../features/assessments/AssessmentHistory'
import { LearningSummary } from '../features/learning/LearningSummary'
import { RetentionDetails } from '../features/retention/RetentionDetails'
import { EditCustomDialog, EditPortfolioDialog } from '../features/skills/SkillEditor'
import { dateTimeLabel, formatMinutes, proficiencyLabel } from '../features/workspace/display'
import { ConfirmAction, QueryView } from '../features/workspace/WorkspaceUI'
import { useWorkspaceQuery } from '../hooks/useWorkspaceQuery'
import { workspaceApi, workspacePath } from '../services/workspaceApi'
import { recallaLink } from '../services/recallaApi'
import { RecallaLink } from '../features/recalla/RecallaContext'
import type { TrackedSkill } from '../types/workspace'

export default function SkillDetail() {
  const { id = '' } = useParams()
  const valid = /^[1-9]\d*$/.test(id)
  const query = useWorkspaceQuery<TrackedSkill>(valid ? workspacePath.skill(id) : null)
  const tracked = query.data
  const [dialog, setDialog] = useState<'profile' | 'custom' | 'archive'>()
  const [status, setStatus] = useState('')

  function saved(message: string) {
    setStatus(message)
    setDialog(undefined)
    query.reload()
  }

  return <>
    <Link to="/skills" className="text-link">Back to My Skills</Link>
    {!valid && <PageHeader title="Skill unavailable" description="Choose a tracked skill from your portfolio." />}
    <QueryView query={query}>
      {tracked && <>
        <PageHeader title={tracked.skill.name} description={tracked.skill.category.name + (tracked.is_archived ? ' · Archived' : '')}
          action={<>{!tracked.is_archived && <Link to={'/practice?skill=' + tracked.id + '&log=1'} className="button primary"><Activity size={17} /> Log practice</Link>}
            <RecallaLink className="button secondary" to={recallaLink('recall', tracked.id)}>Recall this skill</RecallaLink>
            <button className="button secondary" onClick={() => setDialog('profile')}><Pencil size={17} /> Edit skill</button>
            <button className="button secondary" onClick={() => setDialog('archive')}>{tracked.is_archived ? <ArchiveRestore size={17} /> : <Archive size={17} />}{tracked.is_archived ? 'Restore skill' : 'Archive skill'}</button></>} />
        {status && <p className="success-note" role="status">{status}</p>}
        <div className="metrics">
          <Metric icon={Target} title="Self-reported proficiency" value={proficiencyLabel(tracked.proficiency)} caption="Current personal rating" />
          <Metric icon={Clock3} title="Total practice" value={formatMinutes(tracked.practice_minutes)} caption={tracked.practice_sessions + ' logged sessions'} tone="blue" />
          <Metric icon={Activity} title="Days since practice" value={tracked.days_since_practice ?? '—'} caption={dateTimeLabel(tracked.last_practised_at)} tone="amber" />
          <Metric icon={Target} title="Demonstrated competency" value={tracked.has_assessment_evidence ? 'Available' : 'Not yet assessed'} caption="Assessment evidence" tone="purple" />
        </div>
        <Panel title="Learning plan" action={tracked.skill.source === 'private' && <button className="button secondary compact" onClick={() => setDialog('custom')}>Edit private skill</button>}>
          {tracked.skill.description && <p>{tracked.skill.description}</p>}
          <dl className="skill-facts"><dt>Priority</dt><dd className="priority-label">{tracked.priority}</dd><dt>Learning objective</dt><dd>{tracked.objective || 'No objective recorded'}</dd>
            {tracked.notes && <><dt>Notes</dt><dd>{tracked.notes}</dd></>}</dl>
          <Link className="text-link" to={'/practice?skill=' + tracked.id + '#history'}>View practice history</Link>
          {!tracked.is_archived && <LearningSummary mode="skill" skill={tracked.id} />}
        </Panel>
        <EvidencePanel key={tracked.id} tracked={tracked} />
        <AssessmentHistory track={tracked.id} chart />
        <RetentionDetails key={'retention-' + tracked.id} track={tracked.id} />
        {dialog === 'profile' && <EditPortfolioDialog tracked={tracked} onClose={() => setDialog(undefined)} onSave={() => saved('Skill updated.')} />}
        {dialog === 'custom' && <EditCustomDialog skill={tracked.skill} onClose={() => setDialog(undefined)} onSave={() => saved('Private skill updated.')} />}
        {dialog === 'archive' && <ConfirmAction title={tracked.is_archived ? 'Restore this skill?' : 'Archive this skill?'}
          action={tracked.is_archived ? 'Restore skill' : 'Archive skill'} execute={() => workspaceApi.setArchived(tracked.id, !tracked.is_archived)}
          onClose={() => setDialog(undefined)} onSuccess={() => saved(tracked.is_archived ? 'Skill restored.' : 'Skill archived.')}>
          {tracked.is_archived ? 'This skill will return to your active portfolio.' : 'Practice and evidence will remain in your history.'}
        </ConfirmAction>}
      </>}
    </QueryView>
  </>
}
