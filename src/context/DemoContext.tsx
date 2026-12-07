import { createContext, useEffect, useMemo, useState, useSyncExternalStore, type ReactNode } from 'react'
import { createDemoService, type DemoAction } from '../services/demoService'
import { createDemo } from '../data/demo'
import type { DemoState } from '../types/domain'

interface DemoContextValue {
  state: DemoState
  resolvedTheme: 'light' | 'dark'
  storageError: string
  execute(action: DemoAction): Promise<DemoState>
}

export const DemoContext = createContext<DemoContextValue | null>(null)
const systemTheme = () => matchMedia('(prefers-color-scheme: dark)')

function subscribeToSystemTheme(notify: () => void) {
  const query = systemTheme()
  query.addEventListener('change', notify)
  return () => query.removeEventListener('change', notify)
}

export function DemoProvider({ accountId, children }: { accountId: string; children: ReactNode }) {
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
      () => {
        if (active) {
          setState(createDemo())
          setError('Browser-local examples could not be loaded. Reset demo data in Settings to restore them.')
        }
      },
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

  if (!state) return <main className="startup"><p role="status" className="loading"><span /> Loading workspace…</p></main>

  return <DemoContext.Provider value={{ state, resolvedTheme, storageError: error, execute }}>{children}</DemoContext.Provider>
}
