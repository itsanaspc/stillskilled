export function dateKey(date = new Date()) {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return [year, month, day].join('-')
}

export function shiftDate(days: number, from = dateKey()) {
  const date = new Date(from + 'T12:00:00')
  date.setDate(date.getDate() + days)
  return dateKey(date)
}

const dayNumber = (key: string) => Date.parse(key + 'T00:00:00Z') / 86_400_000
export const daysBetween = (from: string, to = dateKey()) => dayNumber(to) - dayNumber(from)

export function formatDate(key?: string, short = false) {
  return key ? new Intl.DateTimeFormat('en', {
    month: 'short', day: 'numeric', ...(short ? {} : { year: 'numeric' }),
  }).format(new Date(key + 'T12:00:00')) : '—'
}
