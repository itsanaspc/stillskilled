import { useState, type FormEvent } from 'react'
import { Dialog, FormError } from '../../components/UI'
import { useDemoAction } from '../../hooks/useDemo'
import { categories, type Category, type Skill } from '../../types/domain'

export function SkillEditor({ skill, onClose }: { skill?: Skill; onClose(): void }) {
  const [name, setName] = useState(skill?.name ?? '')
  const [category, setCategory] = useState<Category>(skill?.category ?? categories[0])
  const { run, error, pending } = useDemoAction()

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (await run({ type: 'saveSkill', skill: { id: skill?.id, name, category } })) onClose()
  }

  return <Dialog title={skill ? 'Edit skill' : 'Add a skill'} onClose={onClose}>
    <form className="form-stack" onSubmit={submit}>
      <label>Skill name<input required minLength={2} maxLength={48} value={name} onChange={(event) => setName(event.target.value)} placeholder="e.g. TypeScript" /></label>
      <label>Category<select value={category} onChange={(event) => setCategory(event.target.value as Category)}>{categories.map((item) => <option key={item}>{item}</option>)}</select></label>
      <p className="field-hint">Use sample skill names. Practice and assessment evidence appear as you record activity.</p>
      <FormError error={error} />
      <div className="dialog-actions"><button type="button" className="button secondary" onClick={onClose}>Cancel</button><button className="button primary" disabled={pending}>Save skill</button></div>
    </form>
  </Dialog>
}

export function RemoveSkill({ skill, onClose, onRemove }: { skill: Skill; onClose(): void; onRemove(): void }) {
  const { run, error, pending } = useDemoAction()
  return <Dialog title={'Remove ' + skill.name + '?'} onClose={onClose}>
    <p>This removes the skill and its practice, scheduled assessments and score history from the local demo.</p>
    <FormError error={error} />
    <div className="dialog-actions"><button className="button secondary" onClick={onClose}>Cancel</button>
      <button className="button danger" disabled={pending} onClick={async () => { if (await run({ type: 'removeSkill', id: skill.id })) onRemove() }}>Remove skill</button></div>
  </Dialog>
}
