import { Link } from 'react-router'
import { Empty, Panel } from '../../components/UI'
import { useWorkspaceQuery } from '../../hooks/useWorkspaceQuery'
import { retentionPath } from '../../services/retentionApi'
import type { EvidenceQuality, RetentionEstimate, RetentionRecommendation, RetentionRisk, RetentionSummary as Summary } from '../../types/retention'
import { QueryView } from '../workspace/WorkspaceUI'

const riskLabels: Record<RetentionRisk, string> = {
  low: 'Low', moderate: 'Moderate', high: 'High', critical: 'Critical', unknown: 'Unknown',
}
const qualityLabels: Record<EvidenceQuality, string> = {
  insufficient: 'Insufficient evidence', limited: 'Limited evidence', stronger: 'Stronger evidence',
}
const riskStyles: Record<RetentionRisk, string> = {
  low: 'low', moderate: 'moderate', high: 'high', critical: 'high', unknown: 'neutral',
}

export function RiskLabel({ risk }: { risk: RetentionRisk }) {
  return <span className={'badge ' + riskStyles[risk]}>{riskLabels[risk]}{risk === 'unknown' ? ' risk' : ' estimated risk'}</span>
}

export function QualityLabel({ quality }: { quality: EvidenceQuality }) {
  return <small>{qualityLabels[quality]}</small>
}

export function RetentionCell({ row, loading, unavailable }: { row?: RetentionEstimate; loading: boolean; unavailable: boolean }) {
  if (loading) return <small>Loading estimate…</small>
  if (unavailable || !row) return <small>Unavailable</small>
  if (row.archived) return <small>Archived · History only</small>
  return <><RiskLabel risk={row.risk} /><QualityLabel quality={row.quality} /></>
}

export function RecommendationLink({ item }: { item: RetentionRecommendation }) {
  const assess = item.recommendation.kind === 'initial' || item.recommendation.kind === 'reassess'
  return <Link className="text-link" to={assess ? '/assessments?skill=' + item.catalogue_skill : '/practice?skill=' + item.user_skill}>
    {assess ? 'View assessments' : 'Open practice'}
  </Link>
}

export function RetentionSummary() {
  const query = useWorkspaceQuery<Summary>(retentionPath.summary)
  return <Panel title="Retention priorities" description="Experimental estimates from qualifying assessments.">
    <QueryView query={query} label="Loading retention priorities…">
      {query.data && (query.data.active_count ? <>
        <ul className="retention-counts" aria-label="Estimated risk counts">{Object.entries(riskLabels).map(([risk, label]) =>
          <li key={risk}><span>{label} risk</span> <strong>{query.data?.risk_counts[risk as RetentionRisk]}</strong></li>)}</ul>
        <ul className="record-list">{query.data.recommendations.map((item) => <li key={item.user_skill}><div>
          <Link className="record-title" to={'/skills/' + item.user_skill}>{item.skill_name}</Link>
          <small>{item.recommendation.title}. {item.recommendation.reason}</small>
        </div><RecommendationLink item={item} /></li>)}</ul>
      </> : <Empty title="No active skills for retention insights"><Link className="text-link" to="/skills">Add a skill</Link></Empty>)}
    </QueryView>
  </Panel>
}
