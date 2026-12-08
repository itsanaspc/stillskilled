import { useState } from 'react'
import { Link } from 'react-router'
import { TrendChart } from '../../components/Charts'
import { Empty, Panel } from '../../components/UI'
import { useWorkspaceQuery } from '../../hooks/useWorkspaceQuery'
import { retentionPath } from '../../services/retentionApi'
import type { RetentionEstimate, RetentionForecast, RetentionHistory } from '../../types/retention'
import type { Page } from '../../types/workspace'
import { dateTimeLabel, formatMinutes } from '../workspace/display'
import { Pager, QueryView } from '../workspace/WorkspaceUI'
import { QualityLabel, RecommendationLink, RiskLabel } from './RetentionSummary'

function Index({ value }: { value: number }) {
  return <span>{value.toFixed(2)} / 100</span>
}

export function RetentionEvidence({ row }: { row: RetentionEstimate }) {
  return <>
    <p className="retention-current"><RiskLabel risk={row.risk} /> <QualityLabel quality={row.quality} /></p>
    <p>{row.risk_reason} {row.quality_reason}</p>
    <dl className="skill-facts">
      <dt>Relative retention index</dt><dd>{row.index === null ? 'Unavailable' : <Index value={row.index} />}</dd>
      <dt>Last assessed</dt><dd>{dateTimeLabel(row.last_assessed_at)}</dd>
      <dt>Last practised</dt><dd>{dateTimeLabel(row.practice.last_at)}</dd>
      <dt>Recorded practice</dt><dd>{formatMinutes(row.practice.total_minutes)} total · {row.practice.recent_sessions} sessions on {row.practice.recent_active_days} days in the last 28 days</dd>
      {row.baseline && <>
        <dt>Measured assessment score</dt><dd><Link to={'/assessments/attempts/' + row.baseline.attempt_id + '/result'}>{row.baseline.score}% on {row.baseline.title}</Link></dd>
        <dt>Baseline evidence</dt><dd>{dateTimeLabel(row.baseline.measured_at)} · {row.baseline.scope} · {row.baseline.difficulty} · version {row.baseline.version} · {row.baseline.grading_method} grading v{row.baseline.grading_version}</dd>
        <dt>Question coverage</dt><dd>{row.baseline.answered} of {row.baseline.questions} answers · {row.observations.comparable_attempts} comparable attempts ({row.observations.recent_comparable_attempts} recent)</dd>
      </>}
    </dl>
    {row.observations.repeated_question_exposure && <p>This baseline may reuse questions from an earlier attempt. Familiarity can affect repeat scores.</p>}
    {row.recommendation && <p><strong>{row.recommendation.title}.</strong> {row.recommendation.reason} <RecommendationLink item={{ ...row, recommendation: row.recommendation }} /></p>}
  </>
}

export function RetentionTrend({ track }: { track: number | string }) {
  const [page, setPage] = useState(1)
  const query = useWorkspaceQuery<Page<RetentionHistory>>(retentionPath.history(track, page))
  const results = query.data?.results
  const points = results ? [...results].reverse().map((item) => ({ date: item.calculation_day, retention: item.index })) : []
  return <Panel title="Saved retention trend" description="UTC snapshots captured by the retention refresh command. Each point uses the baseline and configuration available when captured.">
    <QueryView query={query} label="Loading retention history…">
      {results && (results.length ? <>
        {points.some((point) => point.retention !== null) && <TrendChart data={points} field="retention" label="Saved relative retention index" percent={false} scale100 bars />}
        <ul className="record-list">{results.map((item) => <li key={item.calculation_day}><div>
          <strong>{item.calculation_day}</strong><small>Config v{item.configuration} · {item.index !== null && !item.evidence_available ? 'Source record unavailable' : 'Saved estimate'}</small>
        </div>{item.index === null ? 'Insufficient evidence' : <Index value={item.index} />}</li>)}</ul>
        {query.data && <Pager result={query.data} page={page} onPage={setPage} />}
      </> : <Empty title="No retention snapshots yet">History appears after a snapshot refresh.</Empty>)}
    </QueryView>
  </Panel>
}

function Projection({ track }: { track: number }) {
  const query = useWorkspaceQuery<RetentionForecast>(retentionPath.forecast(track))
  const projection = query.data
  return <Panel title="Experimental retention forecast" description="Assumes no new qualifying assessment and unchanged model settings.">
    <QueryView query={query} label="Loading forecast…">
      {projection && (projection.points.length ? <>
        <TrendChart data={[{ date: 'Now', retention: projection.current_index }, ...projection.points.map((point) => ({ date: '+' + point.days + ' days', retention: point.index }))]}
          field="retention" label="Projected relative retention index" percent={false} scale100 bars />
        <dl className="skill-facts retention-facts">
          {projection.points.map((point) => <div className="retention-fact" key={point.days}>
            <dt>After {point.days} days</dt><dd><Index value={point.index} /></dd>
          </div>)}
          {projection.crossings.map((item) => <div className="retention-fact" key={item.threshold}>
            <dt>Below {item.threshold}</dt><dd>{item.date} UTC{item.already_below ? ' · Already below' : ' · Estimated'}</dd>
          </div>)}
        </dl>
      </> : <Empty title="Forecast unavailable">Complete a qualifying assessment to see a projection.</Empty>)}
    </QueryView>
  </Panel>
}

export function RetentionDetails({ track }: { track: number }) {
  const query = useWorkspaceQuery<RetentionEstimate>(retentionPath.detail(track))
  const record = query.data
  return <>
    <Panel title="Skill retention" description="The experimental index starts at 100 at the baseline. The measured score and practice history are separate.">
      <QueryView query={query} label="Loading retention evidence…">
        {record && (record.archived ? <Empty title="This skill is archived">Saved retention history remains available.</Empty> : <>
          <RetentionEvidence row={record} />
          <details><summary>How this estimate is calculated</summary>
            <p>Assumed half-life: {record.parameters.half_life_days} days. The model uses elapsed time since the qualifying baseline and halves the index after each half-life. Practice informs recommendations.</p>
            <p>Experimental thresholds: low at {record.parameters.low_threshold}, moderate at {record.parameters.moderate_threshold}, high at {record.parameters.high_threshold}, and critical below that. Minimum assessment coverage: {record.parameters.min_coverage}%.</p>
            <p>Configuration v{record.configuration} · {record.algorithm} · Calculated {dateTimeLabel(record.calculated_at)}</p>
          </details>
        </>)}
      </QueryView>
    </Panel>
    {record && !record.archived && <Projection track={track} />}
    {record && <RetentionTrend key={track} track={track} />}
  </>
}
