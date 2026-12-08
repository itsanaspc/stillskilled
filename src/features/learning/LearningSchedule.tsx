import { CalendarDays, CalendarRange, ChartNoAxesColumn, Check, ChevronLeft, ChevronRight, CircleCheck, Clock3, Hourglass, SlidersHorizontal } from 'lucide-react'
import { useEffect, useRef, type KeyboardEvent, type ReactNode } from 'react'
import { daysBetween, shiftDate } from '../../utils/dates'
import type { LearningItem, Plan, Progress, Week } from './types'

export const views = [
  { id: 'today', label: 'Today', icon: CalendarDays },
  { id: 'week', label: 'Weekly Plan', icon: CalendarRange },
  { id: 'insights', label: 'Insights', icon: ChartNoAxesColumn },
] as const
export type LearningView = typeof views[number]['id']

export function LearningHeader({ onPreferences, notice }: { onPreferences(): void; notice: string }) {
  return <header className="lp-header">
    <div><h1>Learning Plan</h1><p>Your next step towards stronger skills.</p>
      <p className={notice ? 'lp-header-notice' : 'sr-only'} role="status" aria-live="polite">{notice}</p>
    </div>
    <button className="button secondary lp-preference-button" onClick={onPreferences}><SlidersHorizontal size={17} aria-hidden="true" />Preferences</button>
  </header>
}

export function LearningTabs({ view, onChange }: { view: LearningView; onChange(view: LearningView): void }) {
  function handleKey(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    const positions: Record<string, number> = {
      ArrowLeft: (index + views.length - 1) % views.length, ArrowRight: (index + 1) % views.length,
      Home: 0, End: views.length - 1,
    }
    if (!(event.key in positions)) return
    const next = views[positions[event.key]].id
    event.preventDefault()
    onChange(next)
    event.currentTarget.parentElement?.querySelector<HTMLButtonElement>('#learning-tab-' + next)?.focus()
  }
  return <div className="lp-tabs" role="tablist" aria-label="Learning Plan views">
    {views.map(({ id, label, icon: Icon }, index) => <button key={id} type="button" role="tab"
      id={'learning-tab-' + id} aria-controls={'learning-view-' + id} aria-selected={view === id}
      tabIndex={view === id ? 0 : -1} onKeyDown={(event) => handleKey(event, index)} onClick={() => onChange(id)}>
      <Icon size={16} aria-hidden="true" /><span>{label}</span>
    </button>)}
  </div>
}

const dateText = (value: string, options: Intl.DateTimeFormatOptions) =>
  new Intl.DateTimeFormat(undefined, { ...options, timeZone: 'UTC' }).format(new Date(value + 'T00:00:00Z'))

export const dayLabel = (value: string) => dateText(value, { weekday: 'long', month: 'long', day: 'numeric' })
export const weekDay = (value: string) => dateText(value, { weekday: 'short' })
export const dayNumber = (value: string) => dateText(value, { day: 'numeric' })
export const pendingItem = (item: LearningItem) => item.state === 'planned' || item.state === 'in_progress'
const countedItem = (item: LearningItem) => !['cancelled', 'rescheduled'].includes(item.state)
export const estimatedMinutes = (items: LearningItem[]) => items.reduce((sum, item) => sum + item.recommendation.minutes, 0)

export function dayCounts(plan: Plan | undefined) {
  const items = plan?.items ?? []
  return {
    planned: items.filter(countedItem).length,
    completed: items.filter((item) => item.state === 'completed').length,
    allocated: estimatedMinutes(items.filter((item) => pendingItem(item) || item.state === 'completed')),
  }
}

export function LearningMetrics({ budget, plan, progress, week }: {
  budget?: number; plan?: Plan; progress?: Progress['days'][number]; week?: Week;
}) {
  const { planned, completed } = dayCounts(plan)
  const minute = (value?: number) => value === undefined ? '—' : <>{value} <small>min</small></>
  const entries = [
    { label: 'Daily budget', value: minute(budget), icon: Clock3 },
    { label: 'Activities completed', value: week ? <>{completed}<small> / {planned}</small></> : '—', icon: CircleCheck },
    { label: 'Time recorded', value: minute(progress?.reported_minutes), icon: CalendarDays },
    { label: 'Planned time remaining', value: minute(week ? estimatedMinutes((plan?.items ?? []).filter(pendingItem)) : undefined), icon: Hourglass },
  ]
  return <dl className="lp-metrics" aria-label="Selected day summary">
    {entries.map(({ label, value, icon: Icon }) => <div key={label}><dt><Icon size={15} aria-hidden="true" />{label}</dt><dd>{value}</dd></div>)}
  </dl>
}

export function LearningWeekStrip({ week, selected, onSelect, compact = false, action }: {
  week: Week; selected: string; onSelect(date: string): void; compact?: boolean; action?: ReactNode;
}) {
  const strip = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const container = strip.current
    const button = container?.querySelector('[aria-pressed="true"]')
    if (!container || !button || container.scrollWidth <= container.clientWidth) return
    const stripBounds = container.getBoundingClientRect()
    const dayBounds = button.getBoundingClientRect()
    if (dayBounds.left < stripBounds.left) container.scrollLeft -= stripBounds.left - dayBounds.left + 4
    else if (dayBounds.right > stripBounds.right) container.scrollLeft += dayBounds.right - stripBounds.right + 4
  }, [selected])
  const first = week.dates[0]
  const last = week.dates.at(-1)!
  const start = dateText(first, { month: 'short', day: 'numeric', ...(first.slice(0, 4) !== last.slice(0, 4) ? { year: 'numeric' } : {}) })
  const end = dateText(last, { month: 'short', day: 'numeric', year: 'numeric' })
  return <section className={'lp-calendar' + (compact ? ' compact' : '')} aria-label="Learning calendar">
    <header className="lp-calendar-header">
      <div>{!compact && <h2>Weekly planner</h2>}<p className="lp-date-range">{start} – {end}</p></div>
      <div className="lp-calendar-controls">
        <button className="icon-button" type="button" aria-label="Previous week" disabled={daysBetween(week.today, selected) < -3642} onClick={() => onSelect(shiftDate(-7, selected))}><ChevronLeft aria-hidden="true" /></button>
        <button className="lp-text-button lp-today-jump" type="button" onClick={() => onSelect(week.today)}>Today</button>
        <button className="icon-button" type="button" aria-label="Next week" disabled={daysBetween(week.today, selected) > 3642} onClick={() => onSelect(shiftDate(7, selected))}><ChevronRight aria-hidden="true" /></button>
      </div>
    </header>
    <div ref={strip} className="lp-week-strip" role="group" aria-label="Days in selected week">
      {week.dates.map((date, index) => {
        const plan = week.results.find((entry) => entry.date === date)
        const { planned, completed, allocated } = dayCounts(plan)
        const learning = week.days.includes(index)
        const caption = planned ? `${completed}/${planned} complete` : learning ? plan ? 'No activities' : 'Learning day' : 'Rest day'
        return <button type="button" key={date} className={'lp-week-day' + (!learning ? ' rest' : '')}
          aria-current={date === week.today ? 'date' : undefined} aria-pressed={date === selected}
          aria-label={`${dayLabel(date)}, ${caption}${allocated ? `, ${allocated} minutes planned` : ''}`}
          onClick={() => onSelect(date)}>
          <span className="lp-weekday-label">{weekDay(date)}</span>
          <strong>{dayNumber(date)}{date === week.today && <span className="lp-today-dot" aria-hidden="true" />}</strong>
          {compact ? <span className="lp-day-marker" aria-hidden="true">{planned > 0 && completed === planned ? <Check size={14} /> : allocated ? `${allocated}m` : !learning ? 'Rest' : '·'}</span>
            : <><span>{allocated ? `${allocated} min planned` : caption}</span>{planned > 0 && <small>{caption}</small>}</>}
        </button>
      })}
    </div>
    {action}
  </section>
}
