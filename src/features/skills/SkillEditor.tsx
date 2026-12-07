import { useState, type FormEvent } from 'react'
import { Dialog, Empty, FormError } from '../../components/UI'
import { useWorkspaceQuery } from '../../hooks/useWorkspaceQuery'
import { getAllWorkspacePages, workspaceApi, workspacePath } from '../../services/workspaceApi'
import type { CatalogueSkill, Category, Level, Page, Priority, TrackedSkill } from '../../types/workspace'
import { Pager, QueryView, useWorkspaceMutation } from '../workspace/WorkspaceUI'
import { proficiencyLevels } from '../workspace/display'

export function useCategories() {
  return useWorkspaceQuery<Category[]>(workspacePath.categories, getAllWorkspacePages<Category>)
}

export function CategoryOptions({ categories }: { categories: Category[] }) {
  return <>{categories.map((category) => <option key={category.id} value={category.slug}>{category.name}</option>)}</>
}

export function ProficiencyOptions() {
  return <>{Object.entries(proficiencyLevels).map(([value, name]) => <option key={value} value={value}>{name}</option>)}</>
}

function CustomFields({ skill, categories }: { skill?: CatalogueSkill; categories: Category[] }) {
  const choices = skill && !categories.some((category) => category.id === skill.category.id)
    ? [...categories, skill.category] : categories
  return <>
    <label>Skill name<input name="name" required maxLength={100} defaultValue={skill?.name} /></label>
    <label>Category<select name="category" required defaultValue={skill?.category.id ?? ''} aria-label="Category">
      <option value="" disabled>Choose a category</option>
      {choices.map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}
    </select></label>
    <label>Description <small>Optional</small><textarea name="description" rows={3} maxLength={2000} defaultValue={skill?.description} /></label>
  </>
}

function customValues(form: HTMLFormElement) {
  const fields = new FormData(form)
  return { name: String(fields.get('name')), category: Number(fields.get('category')), description: String(fields.get('description')) }
}

type ScrollAction = { onClose(): void; onSave(): void }

export function AddSkillDialog({ onClose, onSave }: ScrollAction) {
  const categories = useCategories()
  const [custom, setCustom] = useState(false)
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState('')
  const [page, setPage] = useState(1)
  const [selected, setSelected] = useState<CatalogueSkill>()
  const catalogue = useWorkspaceQuery<Page<CatalogueSkill>>(
    custom ? null : workspacePath.catalogue({ q: search, category, page, page_size: 8 }),
  )
  const mutation = useWorkspaceMutation()

  function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const values = customValues(event.currentTarget)
    void mutation.run(() => workspaceApi.createCustom(values), onSave)
  }

  return <Dialog title="Add skill" onClose={onClose}>
    <div className="page-actions workspace-toolbar">
      <button type="button" aria-pressed={!custom} className={'button ' + (!custom ? 'primary' : 'secondary')} disabled={mutation.pending} onClick={() => setCustom(false)}>Browse catalogue</button>
      <button type="button" aria-pressed={custom} className={'button ' + (custom ? 'primary' : 'secondary')} disabled={mutation.pending} onClick={() => setCustom(true)}>Create custom skill</button>
    </div>
    {custom ? <QueryView query={categories}>
      <form onSubmit={create} className="form-stack">
        <p>Custom skills are visible only in your account.</p>
        <CustomFields categories={categories.data ?? []} />
        <FormError error={mutation.error} />
        <div className="dialog-actions"><button type="button" className="button secondary" onClick={onClose}>Cancel</button><button className="button primary" disabled={mutation.pending}>Save skill</button></div>
      </form>
    </QueryView> : <div className="form-stack">
      <label>Search catalogue<input type="search" value={search} maxLength={100} onChange={(event) => { setSearch(event.target.value); setPage(1); setSelected(undefined) }} /></label>
      <QueryView query={categories}>
        <label>Catalogue category<select aria-label="Catalogue category" value={category} onChange={(event) => { setCategory(event.target.value); setPage(1); setSelected(undefined) }}>
          <option value="">All categories</option><CategoryOptions categories={categories.data ?? []} />
        </select></label>
      </QueryView>
      <QueryView query={catalogue}>
        {catalogue.data && (catalogue.data.results.length ? <>
          <div className="catalogue-results" aria-label="Catalogue results">
            {catalogue.data.results.map((skill) => <label className="catalogue-option" key={skill.id}>
              <input type="radio" name="catalogue-selection" checked={selected?.id === skill.id} onChange={() => setSelected(skill)} />
              <span><strong>{skill.name}</strong><small>{skill.category.name}{skill.source === 'private' && ' · Private'}</small></span>
            </label>)}
          </div>
          <Pager result={catalogue.data} page={page} onPage={(next) => { setPage(next); setSelected(undefined) }} />
        </> : <Empty title="No catalogue skills match" />)}
      </QueryView>
      {selected?.description && <p className="field-hint">{selected.description}</p>}
      <FormError error={mutation.error} />
      <div className="dialog-actions"><button type="button" className="button secondary" onClick={onClose}>Cancel</button>
        <button type="button" className="button primary" disabled={!selected || mutation.pending} onClick={() => {
          if (selected) void mutation.run(() => workspaceApi.addSkill(selected.id), onSave)
        }}>Track skill</button></div>
    </div>}
  </Dialog>
}

export function EditPortfolioDialog({ tracked, onClose, onSave }: ScrollAction & { tracked: TrackedSkill }) {
  const mutation = useWorkspaceMutation()
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const proficiency = fields.get('proficiency')
    void mutation.run(() => workspaceApi.editSkill(tracked.id, {
      proficiency: proficiency ? Number(proficiency) as Level : null,
      priority: fields.get('priority') as Priority,
      objective: String(fields.get('objective')), notes: String(fields.get('notes')),
    }), onSave)
  }
  return <Dialog title="Edit tracked skill" onClose={onClose}>
    <form onSubmit={submit} className="form-stack">
      <label>Self-reported proficiency<select aria-label="Self-reported proficiency" name="proficiency" defaultValue={tracked.proficiency ?? ''}>
        <option value="">Not reported</option><ProficiencyOptions />
      </select></label>
      <label>Priority<select aria-label="Priority" name="priority" defaultValue={tracked.priority}><option value="low">Low</option><option value="normal">Normal</option><option value="high">High</option></select></label>
      <label>Learning objective<textarea name="objective" rows={2} maxLength={500} defaultValue={tracked.objective} /></label>
      <label>Skill notes<textarea name="notes" rows={3} maxLength={2000} defaultValue={tracked.notes} /></label>
      <FormError error={mutation.error} />
      <div className="dialog-actions"><button type="button" className="button secondary" onClick={onClose}>Cancel</button><button className="button primary" disabled={mutation.pending}>Save changes</button></div>
    </form>
  </Dialog>
}

export function EditCustomDialog({ skill, onClose, onSave }: ScrollAction & { skill: CatalogueSkill }) {
  const categories = useCategories()
  const mutation = useWorkspaceMutation()
  return <Dialog title="Edit private skill" onClose={onClose}><QueryView query={categories}>
    <form className="form-stack" onSubmit={(event) => {
      event.preventDefault()
      const { category, ...values } = customValues(event.currentTarget)
      void mutation.run(() => workspaceApi.updateCustom(skill.id, {
        ...values, ...(category === skill.category.id ? {} : { category }),
      }), onSave)
    }}>
      <CustomFields skill={skill} categories={categories.data ?? []} />
      <FormError error={mutation.error} />
      <div className="dialog-actions"><button type="button" className="button secondary" onClick={onClose}>Cancel</button><button className="button primary" disabled={mutation.pending}>Save changes</button></div>
    </form>
  </QueryView></Dialog>
}
