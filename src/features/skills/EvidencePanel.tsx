import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { Dialog, Empty, FormError, Panel } from '../../components/UI'
import { useWorkspaceQuery } from '../../hooks/useWorkspaceQuery'
import { workspaceApi, workspacePath } from '../../services/workspaceApi'
import type { EvidenceRecord, Level, Page, TrackedSkill } from '../../types/workspace'
import { dateTimeLabel, localDateTime, proficiencyLevels } from '../workspace/display'
import { Pager, QueryView, useWorkspaceMutation } from '../workspace/WorkspaceUI'
import { ProficiencyOptions } from './SkillEditor'

function EvidenceDialog({ tracked, onClose, onSave }: { tracked: TrackedSkill; onClose(): void; onSave(): void }) {
  const mutation = useWorkspaceMutation()
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    void mutation.run(() => workspaceApi.addEvidence(tracked.id, {
      value: Number(fields.get('value')) as Level,
      measured_at: new Date(String(fields.get('measured_at'))).toISOString(),
      notes: String(fields.get('notes')),
    }), onSave)
  }
  return <Dialog title="Record self-reported evidence" onClose={onClose}>
    <form className="form-stack" onSubmit={submit}>
      <label>Reported level<select aria-label="Reported level" name="value" defaultValue={tracked.proficiency ?? ''} required>
        <option value="" disabled>Choose a level</option><ProficiencyOptions />
      </select></label>
      <label>Measurement date and time<input name="measured_at" type="datetime-local" required defaultValue={localDateTime()} max={localDateTime()} /></label>
      <label>Evidence notes<textarea name="notes" rows={3} maxLength={2000} /></label>
      <p className="field-hint">This entry records your own report and leaves your current proficiency setting unchanged.</p>
      <FormError error={mutation.error} />
      <div className="dialog-actions"><button type="button" className="button secondary" onClick={onClose}>Cancel</button><button className="button primary" disabled={mutation.pending}>Save evidence</button></div>
    </form>
  </Dialog>
}

export function EvidencePanel({ tracked }: { tracked: TrackedSkill }) {
  const [page, setPage] = useState(1)
  const [open, setOpen] = useState(false)
  const [saved, setSaved] = useState(false)
  const evidence = useWorkspaceQuery<Page<EvidenceRecord>>(workspacePath.evidence(tracked.id, { page }))
  return <Panel title="Competency evidence" description="Review dated observations and their source."
    action={!tracked.is_archived && <button className="button secondary compact" onClick={() => setOpen(true)}>Record evidence</button>}>
    {saved && <p className="success-note" role="status">Self-reported evidence saved.</p>}
    <QueryView query={evidence}>
      {evidence.data && (evidence.data.results.length ? <>
        <ul className="record-list">{evidence.data.results.map((item) => <li key={item.id}>
          <div>{item.assessment ? <>
            <Link className="record-title" to={'/assessments/attempts/' + item.assessment.attempt_id + '/result'}>{item.assessment.assessment.title} · {item.assessment.percentage}%</Link>
            <small className="priority-label">{item.assessment.assessment.scope} · {item.assessment.assessment.difficulty} · Deterministic v{item.assessment.grading_version}</small>
          </> : <strong>{proficiencyLevels[item.value as Level]}</strong>}
            <small>{dateTimeLabel(item.measured_at)}</small>{item.notes && <p className="field-hint">{item.notes}</p>}</div>
          <span className="badge neutral">{item.source === 'self_reported' ? 'Self-reported' : 'Assessment evidence'}</span>
        </li>)}</ul>
        <Pager result={evidence.data} page={page} onPage={setPage} />
      </> : <Empty title="No evidence recorded" />)}
    </QueryView>
    {open && <EvidenceDialog tracked={tracked} onClose={() => setOpen(false)} onSave={() => {
      setOpen(false); setSaved(true); setPage(1); evidence.reload()
    }} />}
  </Panel>
}
