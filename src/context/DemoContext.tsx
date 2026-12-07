import { createContext, useEffect, useMemo, useState, useSyncExternalStore, type ReactNode } from 'react'
import { createDemoService, type DemoAction } from '../services/demoService'
import type { DemoState } from '../types/domain'

interface DemoContextValue {
  state: DemoState
  resolvedTheme: 'light' | 'dark'
  execute(action: DemoAction): Promise<DemoState>
}

export const DemoContext = createContext<DemoContextValue | null>(null)
const systemTheme = () => matchMedia('(prefers-color-scheme: dark)')

function subscribeToSystemTheme(notify: () => void) {
  const query = systemTheme()
  query.addEventListener('change', notify)
  return () => query.removeEventListener('change', notify)
}

export function DemoProvider({ accountId, children, recoveryAction }: { accountId: string; children: ReactNode; recoveryAction: ReactNode }) {
  const demoService = useMemo(() => createDemoService(accountId), [accountId])
  const [state, setState] = useState<DemoState>()
  const [error, setError] = useState('')
  const theme = state?.preferences.theme
  const systemDark = useSyncExternalStore(subscribeToSystemTheme, () => systemTheme().matches)
  const resolvedTheme = theme === 'system' ? (systemDark ? 'dark' : 'light') : theme ?? 'light'

  useEffect(() => {
    let active = true
    demoService.load().then(
      (data) => { if (active) setState(data) },
      () => { if (active) setError('The demo workspace could not be loaded. Reset to restore the sample data.') },
    )
    return () => { active = false }
  }, [demoService])

  useEffect(() => {
    document.documentElement.dataset.theme = resolvedTheme
  }, [resolvedTheme])

  async function execute(action: DemoAction) {
    const next = await demoService.execute(action)
    setState(next)
    setError('')
    return next
  }

  if (!state) return <main className="startup">
    {error ? <div className="panel">
      <h1>Workspace unavailable</h1>
      <p role="alert">{error}</p>
      <button className="button primary" onClick={() => {
        if (window.confirm('Restore the sample workspace and replace existing demo data?')) {
          void execute({ type: 'reset' }).catch(() => setError('The browser blocked local storage. Enable site storage and reload.'))
        }
      }}>Reset sample workspace</button>
      {recoveryAction}
    </div> : <p role="status" className="loading"><span /> Loading demo workspace…</p>}
  </main>

  return <DemoContext.Provider value={{ state, resolvedTheme, execute }}>{children}</DemoContext.Provider>
}
