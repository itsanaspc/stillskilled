import { useCallback, useEffect, useRef, useState, type CSSProperties } from 'react'
import { useLocation, useMatch, useNavigate } from 'react-router'
import { RecallaWorkspace } from '../../pages/Recalla'
import { RecallaMark } from './RecallaCards'
import { useRecallaDock } from './RecallaContext'
import './floating.css'

const conversationPath = (id?: string) => id ? '/recalla/' + encodeURIComponent(id) : '/recalla'

export function RecallaHost({ suspended }: { suspended: boolean }) {
  const dock = useRecallaDock()
  const { status, openRevision } = dock
  const location = useLocation()
  const navigate = useNavigate()
  const match = useMatch('/recalla/:id?')
  const full = Boolean(match)
  const routeId = match?.params.id
  const [previousRoute, setPreviousRoute] = useState(full ? conversationPath(routeId) : '')
  const [selection, setSelection] = useState(routeId)
  const [keyboardOffset, setKeyboardOffset] = useState(0)
  const returnPath = useRef('/dashboard')
  const launcher = useRef<HTMLButtonElement>(null)
  const { hide, opener } = dock
  const panel = useRef<HTMLDivElement>(null)
  const closeButton = useRef<HTMLButtonElement>(null)
  const focusedRevision = useRef(-1)
  const mountedRoute = full ? conversationPath(routeId) : ''

  if (full && previousRoute !== mountedRoute) {
    setPreviousRoute(mountedRoute)
    setSelection(routeId)
  }
  if (!full && previousRoute) setPreviousRoute('')
  const id = full ? routeId : selection
  const eligible = !suspended && !full && status.data?.enabled && !status.data.assessment_active
  const floating = Boolean(eligible && dock.open)
  const mode = full ? 'full' : floating ? 'floating' : 'hidden'

  function select(target?: string) {
    setSelection(target)
    if (full) navigate(conversationPath(target), { replace: true })
  }

  function expand() {
    returnPath.current = location.pathname + location.search + location.hash
    navigate(conversationPath(id))
  }

  const closeFloating = useCallback(() => {
    hide()
    requestAnimationFrame(() => {
      const target = opener.current
      if (target?.isConnected && !panel.current?.contains(target)) target.focus()
      else launcher.current?.focus()
    })
  }, [hide, opener])

  function minimize() {
    if (!full) { closeFloating(); return }
    setSelection(id)
    dock.show()
    navigate(returnPath.current)
  }

  useEffect(() => {
    if (!floating || focusedRevision.current === openRevision) return
    const frame = requestAnimationFrame(() => {
      closeButton.current?.focus()
      focusedRevision.current = openRevision
    })
    return () => cancelAnimationFrame(frame)
  }, [floating, openRevision])

  useEffect(() => {
    if (!floating) return
    const viewport = window.visualViewport
    const measure = () => {
      if (viewport) setKeyboardOffset(Math.max(0, window.innerHeight - viewport.height - viewport.offsetTop))
    }
    viewport?.addEventListener('resize', measure)
    viewport?.addEventListener('scroll', measure)
    const first = requestAnimationFrame(measure)
    return () => {
      cancelAnimationFrame(first)
      viewport?.removeEventListener('resize', measure)
      viewport?.removeEventListener('scroll', measure)
    }
  }, [floating])

  useEffect(() => {
    if (!floating) return
    function escape(event: KeyboardEvent) {
      if (event.key !== 'Escape' || event.defaultPrevented || document.querySelector('dialog[open]')) return
      event.preventDefault()
      closeFloating()
    }
    window.addEventListener('keydown', escape)
    return () => window.removeEventListener('keydown', escape)
  }, [floating, closeFloating])

  return <>
    {eligible && <div className="recalla-launcher">
      <button type="button" ref={launcher} className="recalla-launch-button" aria-label={floating ? 'Minimize Recalla' : 'Ask Recalla'}
        aria-haspopup="dialog" aria-expanded={floating} aria-controls={floating ? 'recalla-floating-panel' : undefined}
        aria-describedby="recalla-launch-tooltip"
        onClick={(event) => {
          if (floating) { minimize(); return }
          dock.show(undefined, event.currentTarget)
        }}><RecallaMark size={30} /></button>
      <span role="tooltip" id="recalla-launch-tooltip" className="recalla-tooltip">{floating ? 'Minimize Recalla' : 'Ask Recalla'}</span>
    </div>}
    {dock.activated && <div ref={panel} id={floating ? 'recalla-floating-panel' : undefined}
      className={floating ? 'recalla-floating-panel' : undefined} hidden={mode === 'hidden'}
      role={floating ? 'dialog' : undefined} aria-label={floating ? 'Recalla assistant' : undefined}
      data-keyboard={floating && keyboardOffset > 100 ? 'open' : undefined}
      style={floating ? { '--recalla-keyboard-offset': keyboardOffset + 'px' } as CSSProperties : undefined}>
      <RecallaWorkspace id={id} select={select} context={dock.context} status={status} mode={mode}
        minimize={minimize} expand={expand} closeButton={closeButton} />
    </div>}
  </>
}
