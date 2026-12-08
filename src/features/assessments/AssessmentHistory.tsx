import { Link } from 'react-router'
import { useState } from 'react'
import { Empty, Panel } from '../../components/UI'
import { TrendChart } from '../../components/Charts'
import { useWorkspaceQuery } from '../../hooks/useWorkspaceQuery'
import { assessmentPath } from '../../services/assessmentApi'
import type { AssessmentResult } from '../../types/assessment'
import type { Page } from '../../types/workspace'
import { dateTimeLabel } from '../workspace/display'
import { Pager, QueryView } from '../workspace/WorkspaceUI'

export function ResultList({ results }: { results: AssessmentResult[] }) {
  return results.length ? <ul className="record-list">
    {results.map((result) => <li key={result.id}><div>
      <Link className="record-title" to={'/assessments/attempts/' + result.attempt_id + '/result'}>{result.assessment.title}</Link>
      <small className="priority-label">{result.assessment.scope} · {result.assessment.difficulty} · {dateTimeLabel(result.completed_at)}</small>
    </div><strong>{result.percentage}%</strong></li>)}
  </ul> : <Empty title="No completed assessments" />
}

export function AssessmentHistory({ track, chart = false }: { track: number; chart?: boolean }) {
  const [page, setPage] = useState(1)
  const history = useWorkspaceQuery<Page<AssessmentResult>>(assessmentPath.history(track) + '?page=' + page)
  const results = history.data?.results ?? []
  const data = results.slice(0, 20).reverse().map((item) => ({
    date: new Date(item.completed_at).toLocaleDateString(), score: item.percentage,
  }))
  return <Panel title="Assessment history" description="Server-graded results with versioned scope and difficulty.">
    <QueryView query={history}>
      {chart && data.length > 0 && <TrendChart data={data} field="score" label="Assessment score" />}
      <ResultList results={results} />
      {history.data && <Pager result={history.data} page={page} onPage={setPage} />}
    </QueryView>
  </Panel>
}
