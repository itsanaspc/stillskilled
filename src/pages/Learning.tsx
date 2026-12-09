import { ArrowDown, BookOpenCheck, CalendarClock, Coffee, Lightbulb, Plus, RotateCw } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router'
import { Empty, FormError } from '../components/UI'
import { FeaturedActivity, LearningActivityDialog, LearningActivityRow, RecommendationMethod, RecommendationRow, type ActivitySelection } from '../features/learning/LearningCards'
import { LearningProgressChart, TopicEvidenceTable } from '../features/learning/LearningInsights'
import { LearningPreferences } from '../features/learning/LearningPreferences'
import { dayLabel, LearningHeader, LearningMetrics, LearningTabs, LearningWeekStrip, pendingItem, type LearningView } from '../features/learning/LearningSchedule'
import type { LearningItem, Preferences, Progress, Recommendation, TopicEvidence, Week } from '../features/learning/types'
import { useWorkspaceMutation } from '../features/workspace/WorkspaceUI'
import { useWorkspaceQuery } from '../hooks/useWorkspaceQuery'
import { mutate } from '../services/apiClient'
import { recallaLink } from '../services/recallaApi'
import { RecallaLink } from '../features/recalla/RecallaContext'
import type { Page } from '../types/workspace'
import { daysBetween } from '../utils/dates'
import './learning.css'

function LearningLoad({ query, label, children }: {
  query: { loading: boolean; error?: string; reload(): void }; label: string; children: ReactNode;
}) {
  if (query.loading) return <div className="lp-load" role="status"><span>{label}</span><i /><i /><i /></div>
  if (query.error) return <div className="lp-load-error"><FormError error={query.error} /><button className="button secondary" onClick={query.reload}>Retry</button></div>
  return children
}

export default function Learning() {
  const [params, setParams] = useSearchParams()
  const skill = params.get('skill')
  const suffix = skill && /^[1-9]\d{0,17}$/.test(skill) ? '&skill=' + skill : ''
  const requestedView = params.get('view')
  const view: LearningView = requestedView === 'week' || requestedView === 'insights' ? requestedView : 'today'
  const date = params.get('date') ?? ''
  const [notice, setNotice] = useState('')
  const [showPreferences, setShowPreferences] = useState(false)
  const [detail, setDetail] = useState<ActivitySelection>()
  const [recommendationCount, setRecommendationCount] = useState(3)
  const [evidenceCount, setEvidenceCount] = useState(12)
  const dateQuery = date ? '?date=' + encodeURIComponent(date) : ''
  const preferences = useWorkspaceQuery<Preferences>('me/learning/preferences/')
  const week = useWorkspaceQuery<Week>('me/learning/plans/' + dateQuery)
  const progress = useWorkspaceQuery<Progress>('me/learning/progress/' + dateQuery)
  const recommendations = useWorkspaceQuery<Page<Recommendation>>(view === 'today'
    ? 'me/learning/recommendations/?page_size=' + Math.min(100, recommendationCount + 1) + suffix : null)
  const evidence = useWorkspaceQuery<Page<TopicEvidence>>(view === 'insights'
    ? 'me/learning/topic-evidence/?page_size=' + evidenceCount + suffix : null)
  const mutation = useWorkspaceMutation()
  const starter = useWorkspaceMutation()
  const chosen = week.data && (date || week.data.today)
  const day = week.data?.results.find((plan) => plan.date === chosen)
  const dailyProgress = progress.data?.days.find((entry) => entry.date === chosen)
  const today = week.data?.today
  const restDay = chosen && week.data ? !week.data.days.includes(week.data.dates.indexOf(chosen)) : false
  const withinRange = Boolean(chosen && today && daysBetween(today, chosen) >= 0 && daysBetween(today, chosen) <= 90)
  const planning = preferences.data?.enabled
  const canGenerate = Boolean(planning && withinRange && !mutation.pending)
  const items = day?.items.filter((item) => item.state !== 'cancelled') ?? []
  const featured = items.find((item) => item.available && item.state === 'in_progress')
    ?? items.find((item) => item.available && item.state === 'planned')
  const scheduledByKey = new Map<string, LearningItem>()
  for (const plan of week.data?.results ?? []) {
    for (const item of plan.items) {
      if ((pendingItem(item) || item.state === 'completed') && (!scheduledByKey.has(item.recommendation.key) || item.date === chosen)) {
        scheduledByKey.set(item.recommendation.key, item)
      }
    }
  }
  const recommendedRows = recommendations.data?.results.filter((row) => row.key !== featured?.recommendation.key) ?? []

  function setOption(key: 'view' | 'date', value: string) {
    setParams((previous) => {
      const next = new URLSearchParams(previous)
      if (value) next.set(key, value)
      else next.delete(key)
      return next
    }, { replace: true, preventScrollReset: true })
  }

  function refresh(message: string) {
    setNotice(message)
    week.reload()
    progress.reload()
    recommendations.reload()
  }

  function generate(weekly: boolean, regenerate = false) {
    if (!chosen) return
    setNotice('')
    void mutation.run(() => mutate('me/learning/plans/generate/', 'POST', { date: chosen, weekly, regenerate }), () =>
      refresh(regenerate ? 'Planned activities refreshed.' : weekly ? 'Weekly plan generated.' : 'Daily plan generated.'))
  }

  function openActivity(selection: ActivitySelection) {
    const { item, action } = selection
    if (item && action === 'start') {
      if (starter.pending) return
      void starter.run(() => mutate<LearningItem>('me/learning/items/' + item.id + '/start/', 'POST', {}), (result) => {
        setDetail({ row: result.recommendation, item: result })
        refresh('Learning activity started.')
      })
    } else {
      setDetail(selection)
    }
  }

  const generationError = <FormError error={mutation.error || starter.error} />
  const dayTitle = chosen === today ? 'Today’s activities' : chosen ? 'Activities for ' + dayLabel(chosen) : 'Daily activities'
  const dailyButton = <button className={'button ' + (view === 'week' ? 'secondary' : 'primary')} disabled={!canGenerate || restDay} onClick={() => generate(false)}>
    <Plus size={17} aria-hidden="true" />{mutation.pending ? 'Updating plan…' : 'Generate daily plan'}
  </button>
  const dayRows = (useFeatured: boolean) => {
    const remaining = useFeatured ? items.filter((item) => item.id !== featured?.id) : items
    return <>
      {useFeatured && featured && <FeaturedActivity item={featured} onSelect={openActivity} />}
      {remaining.length > 0 && <ul className="lp-activity-list" aria-label="Scheduled activities">
        {remaining.map((item) => <LearningActivityRow key={item.id} item={item} onSelect={openActivity} />)}
      </ul>}
      {!items.length && <div className="lp-day-empty">
        <span className="lp-empty-icon">{restDay ? <Coffee aria-hidden="true" /> : <CalendarClock aria-hidden="true" />}</span>
        <div><h3>{restDay ? 'Rest day' : day ? 'No activities fit this plan yet' : 'No plan for this day'}</h3>
          <p>{restDay ? 'Choose another date or update your learning days.' : !planning ? 'Enable planning in Preferences to generate activities.' : day
            ? 'Review suggestions or adjust the daily budget and refresh the plan.'
            : withinRange ? 'Generate a plan based on your skills and available time.' : 'Choose today or a date within the next 90 days to generate a plan.'}</p>
        </div>
      </div>}
      {remaining.length > 0 && !items.some(pendingItem) && items.some((item) => item.state === 'completed') &&
        <p className="lp-day-done"><BookOpenCheck size={16} aria-hidden="true" />You’ve finished the remaining activities for this day.</p>}
    </>
  }

  const suggestions = <aside className="lp-panel lp-recommendations">
    <header className="lp-section-head"><div><h2>Recommended next steps</h2><p>Based on your skills and goals.</p></div><Lightbulb size={20} aria-hidden="true" /></header>
    <LearningLoad query={recommendations} label="Loading recommendations…">
      {recommendedRows.length ? <>
        <ul className="lp-recommendation-list">{recommendedRows.slice(0, recommendationCount).map((row) => <RecommendationRow key={row.key} row={row}
          scheduled={scheduledByKey.get(row.key)} onSelect={openActivity} />)}</ul>
        {(recommendations.data?.next || recommendedRows.length > recommendationCount) && recommendationCount < 100 && <button className="lp-text-button lp-more" onClick={() => setRecommendationCount((count) => Math.min(100, count + 6))}>
          Show more recommendations<ArrowDown size={15} aria-hidden="true" />
        </button>}
      </> : <Empty title={planning === false ? 'Recommendations are paused' : featured ? 'Your next suggestion is in the plan' : 'No recommendations yet'}>
        {planning === false ? <button className="lp-text-button" onClick={() => setShowPreferences(true)}>Open preferences</button>
          : !featured && <>Add a skill to get suggestions. <Link className="text-link" to="/skills">Open My Skills</Link></>}
      </Empty>}
    </LearningLoad>
    <RecallaLink to={recallaLink('plan')} className="lp-text-button lp-more">Explain my recommended activities</RecallaLink>
    <RecommendationMethod />
  </aside>

  return <div className="learning-page">
    <LearningHeader onPreferences={() => setShowPreferences(true)} notice={notice} />
    <LearningTabs view={view} onChange={(next) => setOption('view', next === 'today' ? '' : next)} />
    {planning === false && <p className="lp-notice">Personalized planning is disabled. Saved activities remain available. <button className="lp-text-button" onClick={() => setShowPreferences(true)}>Open preferences</button></p>}
    {preferences.error && <LearningLoad query={preferences} label="Loading preferences…">{null}</LearningLoad>}
    <LearningMetrics budget={day?.budget ?? preferences.data?.daily_minutes} plan={day} progress={dailyProgress} week={week.data} />

    <div role="tabpanel" id="learning-view-today" aria-labelledby="learning-tab-today" tabIndex={0} hidden={view !== 'today'}>
      {view === 'today' && <div className="lp-today-layout">
        <section className="lp-panel lp-today">
          <header className="lp-section-head lp-day-header"><div><h2>{dayTitle}</h2>{chosen && today === chosen && <p>{dayLabel(chosen)}</p>}</div>
            {!day && dailyButton}</header>
          <LearningLoad query={week} label="Loading your plan…">
            {week.data && chosen && <LearningWeekStrip week={week.data} selected={chosen} onSelect={(next) => setOption('date', next)} compact />}
            {generationError}
            {dayRows(true)}
            {day && !items.length && <button className="lp-text-button" disabled={!canGenerate || restDay} onClick={() => generate(false, true)}>Refresh this day</button>}
          </LearningLoad>
        </section>
        {suggestions}
      </div>}
    </div>

    <div role="tabpanel" id="learning-view-week" aria-labelledby="learning-tab-week" tabIndex={0} hidden={view !== 'week'}>
      {view === 'week' && <div className="lp-view-stack">
        <section className="lp-panel lp-week-panel">
          <LearningLoad query={week} label="Loading your weekly plan…">
            {week.data && chosen && <LearningWeekStrip week={week.data} selected={chosen} onSelect={(next) => setOption('date', next)}
              action={<div className="lp-week-actions">
                <label>Jump to date<input type="date" value={chosen} onChange={(event) => { if (event.target.value) setOption('date', event.target.value) }} /></label>
                <div className="lp-inline-actions"><button className="button primary" disabled={!canGenerate} onClick={() => generate(true)}><Plus size={17} aria-hidden="true" />{mutation.pending ? 'Updating plan…' : 'Generate weekly plan'}</button>
                  <button className="lp-text-button" disabled={!canGenerate} onClick={() => generate(true, true)}><RotateCw size={15} aria-hidden="true" />Refresh upcoming activities</button></div>
              </div>} />}
          </LearningLoad>
          {generationError}
        </section>
        <section className="lp-panel"><header className="lp-section-head lp-day-header"><div><h2>{dayTitle}</h2><p>Calendar dates use {preferences.data?.timezone ?? 'your saved timezone'}.</p></div>{dailyButton}</header>
          <LearningLoad query={week} label="Loading your plan…">{dayRows(false)}</LearningLoad>
        </section>
      </div>}
    </div>

    <div role="tabpanel" id="learning-view-insights" aria-labelledby="learning-tab-insights" tabIndex={0} hidden={view !== 'insights'}>
      {view === 'insights' && <div className="lp-view-stack">
        <LearningLoad query={progress} label="Loading learning progress…">{progress.data && <LearningProgressChart progress={progress.data} week={week.data} />}</LearningLoad>
        <LearningLoad query={evidence} label="Loading topic evidence…">{evidence.data && <TopicEvidenceTable evidence={evidence.data.results} timezone={preferences.data?.timezone}
          more={Boolean(evidence.data.next && evidenceCount < 100)} onMore={() => setEvidenceCount((count) => Math.min(100, count + 12))} />}</LearningLoad>
      </div>}
    </div>

    {showPreferences && <LearningPreferences query={preferences} onClose={() => setShowPreferences(false)}
      onSaved={(message) => { setShowPreferences(false); preferences.reload(); refresh(message) }}
      onFeedbackReset={(message) => { setNotice(message); recommendations.reload() }} />}
    {detail && <LearningActivityDialog selection={detail} onClose={() => setDetail(undefined)} onChanged={refresh} />}
  </div>
}
