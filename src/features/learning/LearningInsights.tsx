import { BarChart3, BookOpenCheck, CircleHelp, ClipboardList } from 'lucide-react'
import { Empty } from '../../components/UI'
import { dayLabel, weekDay } from './LearningSchedule'
import type { Progress, TopicEvidence, Week } from './types'

const observation: Record<string, string> = {
  demonstrated: 'Demonstrated answer', review_suggested: 'Review suggested', partial: 'Partial credit',
  stale: 'Stale evidence', insufficient: 'Limited evidence', no_history: 'Not assessed',
}

export function LearningProgressChart({ progress, week }: { progress: Progress; week?: Week }) {
  const scale = Math.max(1, ...progress.days.map((day) => day.planned))
  return <section className="lp-panel lp-insight-progress">
    <header className="lp-section-head"><div><h2>Weekly learning progress</h2><p>Self-reported learning activities and recorded minutes.</p></div><BarChart3 size={21} aria-hidden="true" /></header>
    <div className="lp-week-totals">
      <div><strong>{progress.completed}<small> / {progress.planned}</small></strong><p>Activities completed</p></div>
      <div><strong>{progress.reported_minutes}<small> min</small></strong><p>Time recorded</p></div>
    </div>
    <div className="lp-chart-key"><span><i />Completed</span><span><i />Incomplete</span></div>
    <ul className="lp-progress-chart" aria-label="Learning progress by day">
      {progress.days.map((day, index) => {
        const state = day.planned ? `${day.completed}/${day.planned} completed`
          : week && !week.days.includes(index) ? 'Rest day' : week?.results.some((plan) => plan.date === day.date) ? 'No activities' : 'No plan'
        return <li key={day.date} aria-label={dayLabel(day.date) + ', ' + state}>
          <span>{weekDay(day.date)}</span>
          <div className="lp-progress-track" aria-hidden="true">
            <div className="lp-progress-total" style={{ width: (day.planned / scale * 100) + '%' }}>
              <span style={{ width: (day.planned ? day.completed / day.planned * 100 : 0) + '%' }} />
            </div>
          </div>
          <span>{state}</span>
        </li>
      })}
    </ul>
    {progress.skills.length > 0 && <details className="lp-disclosure"><summary>Progress by skill</summary>
      <ul>{progress.skills.map((row) => <li key={row.user_skill}>{row.skill} · {row.completed}/{row.planned} completed</li>)}</ul>
    </details>}
    {progress.history.length > 0 && <details className="lp-disclosure"><summary>Completed activities</summary>
      <ul>{progress.history.map((item) => <li key={item.id}>{item.title}</li>)}</ul>
    </details>}
    <p className="lp-insight-note"><CircleHelp size={15} aria-hidden="true" />Graded assessment performance is recorded separately.</p>
  </section>
}

export function TopicEvidenceTable({ evidence, timezone, more, onMore }: {
  evidence: TopicEvidence[]; timezone?: string; more: boolean; onMore(): void;
}) {
  const noEvidence = !evidence.some((track) => track.topics.length)
  const formatter = new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric', year: 'numeric', timeZone: timezone ?? 'UTC' })
  return <section className="lp-panel lp-topic-panel">
    <header className="lp-section-head"><div><h2>Topic evidence</h2><p>Observations from your graded assessments.</p></div><ClipboardList size={21} aria-hidden="true" /></header>
    {noEvidence && <Empty title="No graded topic evidence yet">Complete a published assessment to see the topics it covered.</Empty>}
    {evidence.length > 0 && <ul className="lp-topic-list" aria-label="Topic observations">
      <li className="lp-topic-head" aria-hidden="true"><span>Topic and skill</span><span>Observation</span><span>Marks</span><span>Evidence date</span><span>Coverage</span></li>
      {evidence.flatMap((track) => track.topics.length ? track.topics.map((topic) => <li className="lp-topic-row" key={track.user_skill + ':' + topic.topic_id}>
        <div><h3>{topic.topic}</h3><span className="lp-meta">{track.skill}</span></div>
        <span className={'lp-observation lp-observation-' + topic.status}>{observation[topic.status] ?? 'Limited evidence'}</span>
        <span aria-label={`${topic.achieved_marks} of ${topic.available_marks} marks`}>{topic.achieved_marks}/{topic.available_marks}</span>
        <time dateTime={topic.assessed_at}>{formatter.format(new Date(topic.assessed_at))}</time>
        <span>{topic.answered_count}/{topic.question_count} answered</span>
        <details className="lp-disclosure"><summary>Evidence details</summary>
          <p>{topic.limitations}</p>
          <p>{topic.difficulty} · Assessment version {topic.assessment_version_number}</p>
          {!!topic.objectives?.length && <ul>{topic.objectives.map((objective) => <li key={objective}>{objective}</li>)}</ul>}
        </details>
      </li>) : [<li className="lp-topic-row" key={track.user_skill}>
        <div><h3>{track.skill}</h3><span className="lp-meta">No topic observation</span></div>
        <span className="lp-observation">{observation[track.status] ?? 'Limited evidence'}</span>
      </li>])}
    </ul>}
    {more && <button className="button secondary lp-fit" onClick={onMore}>Show more topic evidence</button>}
    <p className="lp-insight-note"><BookOpenCheck size={16} aria-hidden="true" />Each observation covers the questions shown. Sparse evidence may suggest review and cannot establish topic mastery.</p>
  </section>
}
