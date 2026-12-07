import type { FormEvent } from 'react'
import { Dialog, FormError } from '../../components/UI'
import { workspaceApi } from '../../services/workspaceApi'
import type { ActivityType, Level, PracticeRecord, TrackedSkill } from '../../types/workspace'
import { activityLabels, localDateTime } from '../workspace/display'
import { useWorkspaceMutation } from '../workspace/WorkspaceUI'

function scale(value: FormDataEntryValue | null) {
  return value ? Number(value) as Level : null
}

function Rating({ name, value }: { name: 'difficulty' | 'confidence'; value?: Level | null }) {
  const label = name === 'difficulty' ? 'Difficulty' : 'Confidence'
  return <label>{label}<select aria-label={label} name={name} defaultValue={value ?? ''}>
    <option value="">Not reported</option>
    {[1, 2, 3, 4, 5].map((level) => <option key={level} value={level}>{level} of 5</option>)}
  </select></label>
}

export function PracticeDialog({ record, skills, selected, idea, onClose, onSave }: {
  record?: PracticeRecord; skills: TrackedSkill[]; selected?: string; idea?: string; onClose(): void; onSave(): void
}) {
  const mutation = useWorkspaceMutation()

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const values = {
      practised_at: new Date(String(fields.get('practised_at'))).toISOString(),
      duration_minutes: Number(fields.get('duration_minutes')),
      activity_type: fields.get('activity_type') as ActivityType,
      notes: String(fields.get('notes')),
      difficulty: scale(fields.get('difficulty')),
      confidence: scale(fields.get('confidence')),
    }
    void mutation.run(() => record ? workspaceApi.updatePractice(record.id, values)
      : workspaceApi.createPractice(Number(fields.get('user_skill')), values), onSave)
  }

  return <Dialog title={record ? 'Edit practice session' : 'Log practice'} onClose={onClose}>
    <form className="form-stack" onSubmit={submit}>
      {record ? <p className="field-hint">Tracked skill · {record.skill_name}</p> : <label>Tracked skill<select aria-label="Tracked skill" name="user_skill" required
        defaultValue={skills.some((skill) => String(skill.id) === selected) ? selected : ''}>
        <option value="" disabled>Choose a tracked skill</option>
        {skills.map((skill) => <option key={skill.id} value={skill.id}>{skill.skill.name}</option>)}
      </select></label>}
      <label>Practice date and time<input type="datetime-local" required name="practised_at" defaultValue={localDateTime(record?.practised_at)} max={localDateTime()} /></label>
      <div className="two-col">
        <label>Duration in minutes<input name="duration_minutes" type="number" min={1} max={480} step={1} required defaultValue={record?.duration_minutes} /></label>
        <label>Activity type<select aria-label="Activity type" name="activity_type" required defaultValue={record?.activity_type ?? 'exercise'}>
          {Object.entries(activityLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select></label>
      </div>
      <div className="two-col"><Rating name="difficulty" value={record?.difficulty} /><Rating name="confidence" value={record?.confidence} /></div>
      <label>Practice notes <small>Optional</small><textarea name="notes" rows={3} maxLength={2000} defaultValue={record?.notes ?? idea} /></label>
      <FormError error={mutation.error} />
      <div className="dialog-actions"><button type="button" className="button secondary" onClick={onClose}>Cancel</button><button className="button primary" disabled={mutation.pending}>{record ? 'Save changes' : 'Save session'}</button></div>
    </form>
  </Dialog>
}
