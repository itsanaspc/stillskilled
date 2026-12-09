import { useRef, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { Empty, FormError, Panel } from '../../components/UI'
import { useWorkspaceQuery } from '../../hooks/useWorkspaceQuery'
import { adaptiveApi, adaptivePath, adaptiveStatus, type AdaptiveHistoryRow, type AdaptiveSkill } from '../../services/adaptiveApi'
import type { Page } from '../../types/workspace'
import { Pager, QueryView, useWorkspaceMutation } from '../workspace/WorkspaceUI'

export function AdaptiveCatalogue({ initialSkill }: { initialSkill: string }) {
  const query = useWorkspaceQuery<{ skills: AdaptiveSkill[] }>(adaptivePath.availability)
  const [selected, setSelected] = useState('')
  const [difficulty, setDifficulty] = useState('')
  const receipt = useRef<{ track: number; difficulty: string; id: string } | null>(null)
  const mutation = useWorkspaceMutation()
  const navigate = useNavigate()
  const skills = query.data?.skills ?? []
  const skill = skills.find((entry) => String(entry.user_skill) === selected)
    ?? skills.find((entry) => String(entry.skill_id) === initialSkill)
    ?? skills.find((entry) => entry.available || entry.resume_attempt)
    ?? skills[0]

  function start(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!skill?.available || mutation.pending) return
    if (receipt.current?.track !== skill.user_skill || receipt.current.difficulty !== difficulty) {
      receipt.current = { track: skill.user_skill, difficulty, id: crypto.randomUUID() }
    }
    const { track, id } = receipt.current
    void mutation.run(() => adaptiveApi.start(track, id, difficulty), (attempt) => navigate(adaptivePath.run(attempt.id)))
  }

  return <Panel title="Adaptive Assessment" description="Answer one question at a time. Your answers help choose the next question while the assessment covers core topics.">
    <QueryView query={query}>
      {skill ? <form className="form-stack adaptive-start" onSubmit={start}>
        <label>Tracked skill
          <select value={skill.user_skill} onChange={(event) => setSelected(event.target.value)} disabled={mutation.pending}>
            {skills.map((entry) => <option key={entry.user_skill} value={entry.user_skill}>{entry.skill_name}</option>)}
          </select>
        </label>
        {skill.resume_attempt ? <Link className="button primary" to={adaptivePath.run(skill.resume_attempt)}>Resume adaptive assessment</Link>
          : skill.available ? <>
            <label>Starting difficulty
              <select value={difficulty} onChange={(event) => setDifficulty(event.target.value)} disabled={mutation.pending}>
                <option value="">Automatic</option>
                <option value="beginner">Beginner</option>
                <option value="intermediate">Intermediate</option>
                <option value="advanced">Advanced</option>
              </select>
            </label>
            <p className="field-hint">{skill.minimum} question target · Up to {skill.maximum} questions · {skill.duration_minutes} minutes</p>
            <p className="field-hint">This experimental assessment reports performance on the questions you receive.</p>
            <FormError error={mutation.error} />
            <button className="button primary" disabled={mutation.pending}>Start adaptive assessment</button>
          </> : <p role="status">Adaptive assessment is unavailable for {skill.skill_name} because its published question pool does not yet meet the coverage requirements.</p>}
      </form> : <Empty title="Track a skill to check adaptive availability"><Link to="/skills">Go to Skills</Link></Empty>}
    </QueryView>
  </Panel>
}

export function AdaptiveHistory() {
  const [page, setPage] = useState(1)
  const query = useWorkspaceQuery<Page<AdaptiveHistoryRow>>(adaptivePath.history(page))
  return <Panel title="Adaptive assessment history">
    <QueryView query={query}>
      {query.data?.results.length ? <>
        <ul className="record-list">{query.data.results.map((attempt) => <li key={attempt.id}>
          <div><strong>{attempt.skill_name}</strong><small>{new Date(attempt.started_at).toLocaleString()} · {adaptiveStatus[attempt.status]}</small></div>
          <Link className="text-link" to={adaptivePath.run(attempt.id)}>{attempt.status === 'in_progress' ? 'Resume adaptive attempt' : 'View adaptive result'}</Link>
        </li>)}</ul>
        <Pager result={query.data} page={page} onPage={setPage} />
      </> : <Empty title="No adaptive attempts to show" />}
    </QueryView>
  </Panel>
}
