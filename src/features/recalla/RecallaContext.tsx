import { createContext, useCallback, useContext, useRef, useState, type ReactNode, type RefObject } from 'react'
import { Link, useLocation, useMatch, type LinkProps } from 'react-router'
import { useRecallaStatus } from './useRecallaStatus'

interface DockState {
  open: boolean
  activated: boolean
  openRevision: number
  status: ReturnType<typeof useRecallaStatus>
  context: URLSearchParams | null
  opener: RefObject<HTMLElement | null>
  show(context?: URLSearchParams, source?: HTMLElement): void
  hide(): void
}

const Dock = createContext<DockState | null>(null)

export function RecallaProvider({ children }: { children: ReactNode }) {
  const { search } = useLocation()
  const full = Boolean(useMatch('/recalla/:id?'))
  const routeSearch = full ? search : ''
  const [previousSearch, setPreviousSearch] = useState(routeSearch)
  const [context, setContext] = useState(() => routeSearch ? new URLSearchParams(routeSearch) : null)
  const status = useRecallaStatus()
  const [open, setOpen] = useState(false)
  const [openRevision, setOpenRevision] = useState(0)
  const [activated, setActivated] = useState(full)

  if (routeSearch !== previousSearch) {
    setPreviousSearch(routeSearch)
    if (routeSearch) setContext(new URLSearchParams(routeSearch))
  }
  if (full && !activated) setActivated(true)

  const opener = useRef<HTMLElement | null>(null)
  const show = useCallback((next?: URLSearchParams, source?: HTMLElement) => {
    if (next) setContext(next)
    if (source) opener.current = source
    setActivated(true)
    setOpen(true)
    setOpenRevision((previous) => previous + 1)
  }, [])
  const hide = useCallback(() => setOpen(false), [])

  return <Dock.Provider value={{ open, activated, openRevision, status, context, opener, show, hide }}>{children}</Dock.Provider>
}

export function useRecallaDock() {
  const dock = useContext(Dock)
  if (!dock) throw new Error('Recalla requires an authenticated workspace.')
  return dock
}

export function RecallaLink({ to, onClick, ...props }: LinkProps & { to: string }) {
  const { show, status } = useRecallaDock()
  const disabled = status.data && (!status.data.enabled || status.data.assessment_active)
  return <Link {...props} to={to} aria-disabled={disabled} data-recalla-context-link
    title={disabled ? (status.data?.assessment_active ? 'Recalla is paused during your assessment' : 'Recalla is unavailable') : props.title}
    onClick={(event) => {
    if (disabled) { event.preventDefault(); return }
    onClick?.(event)
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey ||
      event.shiftKey || event.altKey || (props.target && props.target !== '_self')) return
    event.preventDefault()
    show(new URLSearchParams(new URL(to, window.location.origin).search), event.currentTarget)
  }} />
}
