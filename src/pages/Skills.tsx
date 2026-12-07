import { useState } from 'react'
import { Pencil, Plus, Search, Trash2 } from 'lucide-react'
import { Link } from 'react-router'
import { DemoNote, Empty, PageHeader, RiskBadge } from '../components/UI'
import { RemoveSkill, SkillEditor } from '../features/skills/SkillEditor'
import { risks, summaries } from '../features/competency/metrics'
import { useDemo } from '../hooks/useDemo'
import { categories, type Skill } from '../types/domain'
import { formatDate } from '../utils/dates'

export default function Skills() {
  const { state } = useDemo()
  const [query, setQuery] = useState('')
  const [category, setCategory] = useState('')
  const [risk, setRisk] = useState('')
  const [sort, setSort] = useState('name')
  const [editor, setEditor] = useState<Skill | 'new' | null>(null)
  const [removing, setRemoving] = useState<Skill | null>(null)
  const [status, setStatus] = useState('')
  const rows = summaries(state).filter((item) => item.skill.name.toLowerCase().includes(query.trim().toLowerCase())
    && (!category || item.skill.category === category)
    && (!risk || (item.risk ?? 'Insufficient data') === risk)).sort((a, b) => {
    if (sort === 'score') return (b.result?.score ?? -1) - (a.result?.score ?? -1)
    if (sort === 'refresh') return a.next.localeCompare(b.next)
    if (sort === 'practice') return (b.practice?.date ?? '').localeCompare(a.practice?.date ?? '')
    return a.skill.name.localeCompare(b.skill.name)
  })

  return <>
    <PageHeader title="My Skills" description="Track your technical skills and review the evidence behind each one." action={<button className="button primary" onClick={() => setEditor('new')}><Plus size={18} /> Add skill</button>} />
    <DemoNote>Assessment scores reflect demo quiz evidence. Estimated risk uses practice recency. Newly added skills need a practice log before a risk level is shown.</DemoNote>
    <section className="panel table-panel" aria-label="Tracked skills">
      <div className="table-toolbar">
        <label className="search"><Search size={18} /><input type="search" aria-label="Search skills" placeholder="Search skills…" value={query} onChange={(event) => setQuery(event.target.value)} /></label>
        <select aria-label="Filter by category" value={category} onChange={(event) => setCategory(event.target.value)}><option value="">All categories</option>{categories.map((item) => <option key={item}>{item}</option>)}</select>
        <select aria-label="Filter by estimated risk" value={risk} onChange={(event) => setRisk(event.target.value)}><option value="">All risk levels</option>{[...risks, 'Insufficient data'].map((item) => <option key={item}>{item}</option>)}</select>
        <select aria-label="Sort skills" value={sort} onChange={(event) => setSort(event.target.value)}><option value="name">Name A–Z</option><option value="score">Highest score</option><option value="refresh">Next refresh</option><option value="practice">Recent practice</option></select>
      </div>
      {rows.length ? <div className="table-scroll" tabIndex={0} role="region" aria-label="Skill portfolio table"><table><thead><tr><th>Skill</th><th>Last practice</th><th>Last score</th><th>Estimated risk</th><th>Next practice</th><th>Actions</th></tr></thead>
        <tbody>{rows.map((item) => <tr key={item.skill.id}>
          <td><Link className="cell-title" to={'/skills/' + item.skill.id}>{item.skill.name}</Link><small>{item.skill.category}</small></td>
          <td>{formatDate(item.practice?.date)}</td><td>{item.result ? item.result.score + '%' : '—'}</td><td><RiskBadge risk={item.risk} /></td>
          <td>{item.practice ? formatDate(item.next) : 'Log first session'}</td>
          <td><div className="row-actions"><button className="icon-button" aria-label={'Edit ' + item.skill.name} onClick={() => setEditor(item.skill)}><Pencil size={16} /></button><button className="icon-button" aria-label={'Remove ' + item.skill.name} onClick={() => setRemoving(item.skill)}><Trash2 size={16} /></button></div></td>
        </tr>)}</tbody>
      </table></div> : <Empty title={state.skills.length ? 'No matching skills' : 'Your skill portfolio is empty'}>
        {state.skills.length ? <button className="text-link" onClick={() => { setQuery(''); setCategory(''); setRisk('') }}>Clear filters</button> : <button className="text-link" onClick={() => setEditor('new')}>Add your first skill</button>}
      </Empty>}
      <p className="table-footer" role="status">{rows.length} of {state.skills.length} skills{status && ' · ' + status}</p>
    </section>
    {editor && <SkillEditor skill={editor === 'new' ? undefined : editor} onClose={() => setEditor(null)} />}
    {removing && <RemoveSkill skill={removing} onClose={() => setRemoving(null)} onRemove={() => { setStatus(removing.name + ' removed'); setRemoving(null) }} />}
  </>
}
