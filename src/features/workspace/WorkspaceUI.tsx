import type { ReactNode } from 'react'
import { Dialog, FormError } from '../../components/UI'
import type { Page } from '../../types/workspace'
import { describeError } from '../../services/apiClient'
import { useState } from 'react'

export function QueryView({ query, children, label = 'Loading records…' }: {
  query: { loading: boolean; error?: string; reload(): void }; children: ReactNode; label?: string
}) {
  if (query.loading) return <p className="workspace-feedback loading" role="status"><span />{label}</p>
  if (query.error) return <div className="workspace-feedback"><FormError error={query.error} /><button className="button secondary compact" onClick={query.reload}>Retry</button></div>
  return children
}

export function Pager({ result, page, onPage }: { result: Page<unknown>; page: number; onPage(page: number): void }) {
  if (!result.next && !result.previous) return null
  return <div className="workspace-pager">
    <button type="button" className="button secondary compact" disabled={!result.previous} onClick={() => onPage(page - 1)}>Previous</button>
    <span>Page {page} · {result.count} records</span>
    <button type="button" className="button secondary compact" disabled={!result.next} onClick={() => onPage(page + 1)}>Next</button>
  </div>
}

export function useWorkspaceMutation() {
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  async function run<T>(action: () => Promise<T>, onSuccess: (result: T) => void) {
    setPending(true)
    setError('')
    try { onSuccess(await action()) }
    catch (failure) { setError(describeError(failure)) }
    finally { setPending(false) }
  }
  return { error, pending, run }
}

export function ConfirmAction({ title, children, action, destructive, execute, onClose, onSuccess }: {
  title: string; children: ReactNode; action: string; destructive?: boolean;
  execute(): Promise<unknown>; onClose(): void; onSuccess(): void
}) {
  const mutation = useWorkspaceMutation()
  return <Dialog title={title} onClose={onClose}>
    <p>{children}</p><FormError error={mutation.error} />
    <div className="dialog-actions">
      <button type="button" className="button secondary" disabled={mutation.pending} onClick={onClose}>Cancel</button>
      <button type="button" className={'button ' + (destructive ? 'danger' : 'primary')} disabled={mutation.pending}
        onClick={() => void mutation.run(execute, onSuccess)}>{action}</button>
    </div>
  </Dialog>
}
