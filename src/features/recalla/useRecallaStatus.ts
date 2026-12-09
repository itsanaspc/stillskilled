import { useCallback, useEffect, useRef, useState } from 'react'
import { describeError, request } from '../../services/apiClient'
import { watchAssessmentActivity } from '../../services/assessmentActivity'
import { recallaPath, type RecallaStatus } from '../../services/recallaApi'

export function useRecallaStatus() {
  const [data, setData] = useState<RecallaStatus>()
  const [error, setError] = useState<string>()
  const flight = useRef<AbortController | null>(null)

  const refresh = useCallback((invalidate = false) => {
    if (invalidate) flight.current?.abort()
    else if (flight.current) return
    const controller = new AbortController()
    flight.current = controller
    void request<RecallaStatus>(recallaPath.status, { signal: controller.signal }).then(
      (status) => {
        if (controller.signal.aborted) return
        setData(status)
        setError(undefined)
      },
      (failure: unknown) => {
        if (controller.signal.aborted) return
        setData(undefined)
        setError(describeError(failure))
      },
    ).finally(() => {
      if (flight.current === controller) flight.current = null
    })
  }, [])

  useEffect(() => {
    const initial = window.setTimeout(() => refresh(), 0)
    const onVisible = () => { if (document.visibilityState === 'visible') refresh() }
    const interval = window.setInterval(onVisible, 15_000)
    const stopWatching = watchAssessmentActivity((active) => {
      if (active) setData((current) => current && { ...current, assessment_active: true })
      refresh(true)
    })
    window.addEventListener('focus', onVisible)
    document.addEventListener('visibilitychange', onVisible)
    return () => {
      window.clearTimeout(initial)
      window.clearInterval(interval)
      stopWatching()
      window.removeEventListener('focus', onVisible)
      document.removeEventListener('visibilitychange', onVisible)
      flight.current?.abort()
      flight.current = null
    }
  }, [refresh])

  const reload = useCallback(() => refresh(true), [refresh])
  return { data, error, loading: !data && !error, reload }
}
