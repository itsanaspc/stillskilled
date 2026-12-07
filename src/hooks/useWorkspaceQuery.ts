import { useEffect, useState } from 'react'
import { describeError } from '../services/apiClient'
import { getWorkspaceData } from '../services/workspaceApi'

type Result<T> = { key: string; data: T; error?: undefined } | { key: string; error: string; data?: undefined }

export function useWorkspaceQuery<T>(path: string | null, load: (path: string, signal: AbortSignal) => Promise<T> = getWorkspaceData<T>) {
  const [revision, setRevision] = useState(0)
  const [result, setResult] = useState<Result<T>>()
  const key = path + '|' + revision
  useEffect(() => {
    if (!path) return
    const controller = new AbortController()
    void load(path, controller.signal).then(
      (data) => { if (!controller.signal.aborted) setResult({ key, data }) },
      (failure: unknown) => { if (!controller.signal.aborted) setResult({ key, error: describeError(failure) }) },
    )
    return () => controller.abort()
  }, [key, load, path])
  const current = path && result?.key === key ? result : undefined
  return { data: current?.data, error: current?.error, loading: Boolean(path && !current), reload: () => setRevision((value) => value + 1) }
}
