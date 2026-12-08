import { Link } from 'react-router'
import { Panel } from '../../components/UI'
import { useWorkspaceQuery } from '../../hooks/useWorkspaceQuery'
import type { Page } from '../../types/workspace'
import { QueryView } from '../workspace/WorkspaceUI'
import type { Progress, Recommendation } from './types'

export function LearningSummary({ mode, skill }: { mode: 'overview' | 'progress' | 'skill'; skill?: number }) {
  const progress = useWorkspaceQuery<Progress>(mode !== 'skill' ? 'me/learning/progress/' : null)
  const next = useWorkspaceQuery<Page<Recommendation>>(mode === 'skill' && skill ? 'me/learning/recommendations/?page_size=1&skill=' + skill : null)
  if (mode === 'skill') return <div><QueryView query={next} label="Loading learning suggestion…">
    {next.data?.results[0] && <>Suggested next step: {next.data.results[0].title}. </>}
    <Link className="text-link" to={'/learning?skill=' + skill}>View learning suggestions for this skill</Link>
  </QueryView></div>
  return <Panel title={mode === 'progress' ? 'Learning plan progress' : 'Your learning plan'} action={<Link className="text-link" to="/learning">Open Learning Plan</Link>}>
    <QueryView query={progress} label="Loading learning progress…">
      {progress.data?.planned
        ? <p>{progress.data.completed} of {progress.data.planned} activities completed this week · {progress.data.reported_minutes} minutes recorded.</p>
        : <p>Build a weekly plan that fits your available time.</p>}
    </QueryView>
  </Panel>
}
