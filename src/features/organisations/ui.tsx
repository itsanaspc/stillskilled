import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { Dialog, FormError } from '../../components/UI'
import { describeError, mutate } from '../../services/apiClient'
import { useWorkspaceQuery } from '../../hooks/useWorkspaceQuery'
import { Pager, QueryView } from '../workspace/WorkspaceUI'
import type { Page } from '../../types/workspace'
import { statusLabels } from './api'

export function Editor<T>({ title, action, path, method = 'POST', close, saved, fields, read, wide = false }: {
  title: string; action: string; path: string; method?: 'POST' | 'PATCH' | 'DELETE'
  close(): void; saved(result: T): void; fields: ReactNode; read?(data: FormData): object; wide?: boolean
}) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const flight = useRef<AbortController | null>(null)
  useEffect(() => () => flight.current?.abort(), [])
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (flight.current) return
    setError('')
    setBusy(true)
    const controller = new AbortController()
    flight.current = controller
    try {
      const data = new FormData(event.currentTarget)
      const result = await mutate<T>(path, method, read ? read(data) : undefined, controller.signal)
      if (!controller.signal.aborted) saved(result)
    } catch (failure) {
      if (!controller.signal.aborted) setError(describeError(failure))
    } finally {
      if (!controller.signal.aborted) setBusy(false)
      flight.current = null
    }
  }
  return <Dialog title={title} onClose={close} className={wide ? 'org-editor-wide' : ''}>
    <form onSubmit={submit} className="form-stack">
      <fieldset className="org-form-fields" disabled={busy}>{fields}</fieldset>
      <FormError error={error} />
      <div className="dialog-actions"><button type="button" className="button secondary" onClick={close}>Cancel</button>
        <button className="button primary" disabled={busy}>{busy ? 'Saving…' : action}</button></div>
    </form>
  </Dialog>
}

export function Paged<T>({ path, children }: { path: string; children(rows: T[]): ReactNode }) {
  const [position, setPosition] = useState({ path, page: 1 })
  const page = position.path === path ? position.page : 1
  const query = useWorkspaceQuery<Page<T>>(path + (path.includes('?') ? '&' : '?') + 'page=' + page)
  return <QueryView query={query}>
    {query.data && <>{children(query.data.results)}<Pager result={query.data} page={page} onPage={(next) => setPosition({ path, page: next })} /></>}
  </QueryView>
}

export const text = (data: FormData, key: string) => String(data.get(key) ?? '')
export const id = (data: FormData, key: string) => Number(text(data, key)) || null
export const strings = (data: FormData, ...keys: string[]) => Object.fromEntries(keys.map((key) => [key, text(data, key)]))
export function Status({ value }: { value: string }) {
  return <span className={'org-status org-status-' + value}>{statusLabels[value] ?? value.replaceAll('_', ' ')}</span>
}

export function ErrorBoundaryNotice({ error }: { error: string }) {
  return <p className="org-note" role="alert">{error}</p>
}

