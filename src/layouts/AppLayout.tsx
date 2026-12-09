import { useEffect, useRef, useState, type KeyboardEvent as ReactKeyboardEvent } from 'react'
import { Activity, BarChart3, BookOpenCheck, Building2, LayoutDashboard, ListChecks, LogOut, Menu, PanelLeftClose, PanelLeftOpen, Settings, ShieldCheck, Target, X } from 'lucide-react'
import { Link, NavLink, Outlet, useLocation } from 'react-router'
import { Brand, ThemeToggle } from '../components/UI'
import { useAuth } from '../hooks/useAuth'
import { RecallaHost } from '../features/recalla/RecallaHost'
import { WorkspaceSwitcher } from '../features/organisations/WorkspaceSwitcher'
import '../pages/organisation.css'

const links = [
  { to: '/dashboard', name: 'Overview', icon: LayoutDashboard },
  { to: '/skills', name: 'My Skills', icon: Target },
  { to: '/assessments', name: 'Assessments', icon: ListChecks },
  { to: '/practice', name: 'Practice Centre', icon: Activity },
  { to: '/learning', name: 'Learning Plan', icon: BookOpenCheck },
  { to: '/analytics', name: 'Analytics', icon: BarChart3 },
  { to: '/passport', name: 'Competency Passport', icon: ShieldCheck },
  { to: '/organisation', name: 'Organisations', icon: Building2 },
  { to: '/settings', name: 'Settings', icon: Settings },
]

export function SignOutButton() {
  const { logout } = useAuth()
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')

  async function signOut() {
    setPending(true)
    setError('')
    try { await logout() }
    catch (failure) { setError(failure instanceof Error ? failure.message : 'Sign-out could not be completed.') }
    finally { setPending(false) }
  }

  return <div className="theme-control">
    <button type="button" className="icon-button" title="Sign out" aria-label="Sign out" disabled={pending} onClick={() => void signOut()}><LogOut /></button>
    {error && <span className="theme-error" role="alert">{error}</span>}
  </div>
}

export function AppLayout() {
  const [collapsed, setCollapsed] = useState(false)
  const [mobile, setMobile] = useState(false)
  const menuButton = useRef<HTMLButtonElement>(null)
  const closeButton = useRef<HTMLButtonElement>(null)
  const { pathname } = useLocation()
  const { state } = useAuth()
  const current = links.find((entry) => pathname === entry.to || pathname.startsWith(entry.to + '/'))
  const initials = state.status === 'authenticated'
    ? [state.user.first_name, state.user.last_name].map((part) => part[0] ?? '').join('').toUpperCase()
    : ''

  useEffect(() => {
    if (!mobile) return
    const opener = menuButton.current
    const media = matchMedia('(max-width: 768px)')
    const closeAtDesktop = () => { if (!media.matches) setMobile(false) }
    const focusDrawer = requestAnimationFrame(() => closeButton.current?.focus())
    media.addEventListener('change', closeAtDesktop)
    return () => {
      cancelAnimationFrame(focusDrawer)
      media.removeEventListener('change', closeAtDesktop)
      requestAnimationFrame(() => opener?.focus())
    }
  }, [mobile])

  function handleDrawerKeys(event: ReactKeyboardEvent<HTMLElement>) {
    if (!mobile) return
    if (event.key === 'Escape') { setMobile(false); return }
    if (event.key !== 'Tab') return
    const controls = [...event.currentTarget.querySelectorAll<HTMLElement>('a, button')].filter((item) => item.getClientRects().length)
    const first = controls[0]
    const last = controls.at(-1)
    const target = event.shiftKey && document.activeElement === first ? last :
      !event.shiftKey && document.activeElement === last ? first : undefined
    if (target) { event.preventDefault(); target.focus() }
  }

  return <div className={'app-shell ' + (collapsed ? 'collapsed' : '') + (mobile ? ' mobile-open' : '')}>
    <a className="skip" href="#main-content">Skip to content</a>
    {mobile && <button tabIndex={-1} className="scrim" aria-label="Dismiss navigation overlay" onClick={() => setMobile(false)} />}
    <aside className="sidebar" id="workspace-navigation" onKeyDown={handleDrawerKeys} role={mobile ? 'dialog' : undefined} aria-modal={mobile || undefined} aria-label={mobile ? 'Workspace navigation' : undefined}>
      <div className="sidebar-brand"><Brand onNavigate={() => setMobile(false)} /><button ref={closeButton} className="icon-button mobile-close" aria-label="Close navigation" onClick={() => setMobile(false)}><X /></button></div>
      <div className="sidebar-main">
        <p className="nav-caption">Workspace</p>
        <nav aria-label="Workspace">
          {links.slice(0, 7).map(({ to, name, icon: Icon }) => <NavLink key={to} to={to} title={name} aria-label={name} onClick={() => setMobile(false)}><Icon size={19} /><span>{name}</span></NavLink>)}
        </nav>
        <p className="nav-caption manage-caption">Manage</p>
        <nav aria-label="Manage">
          {links.slice(7).map(({ to, name, icon: Icon }) => <NavLink key={to} to={to} title={name} aria-label={name} onClick={() => setMobile(false)}><Icon size={19} /><span>{name}</span></NavLink>)}
        </nav>
      </div>
      <div className="sidebar-bottom"><span className="sidebar-demo"><BookOpenCheck size={17} /><span>Personal workspace</span></span>
        <button className="icon-button collapse-control" aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} onClick={() => setCollapsed(!collapsed)}>{collapsed ? <PanelLeftOpen /> : <PanelLeftClose />}</button></div>
    </aside>
    <div className="app-body" inert={mobile}>
      <header className="topbar">
        <div className="topbar-start"><button ref={menuButton} className="icon-button mobile-menu" aria-label="Open navigation" aria-expanded={mobile} aria-controls="workspace-navigation" onClick={() => setMobile(true)}><Menu /></button>
          {!/^\/organisation(?:\/|$)/.test(pathname) && <span className="breadcrumb">Workspace <span>/</span> <strong>{current?.name ?? (/^\/recalla(?:\/|$)/.test(pathname) ? 'Recalla AI' : 'Demo')}</strong></span>}
          <WorkspaceSwitcher /></div>
        <div className="topbar-actions">{/\/demo(\/|$)/.test(pathname) && <span className="badge demo-badge">Simulated data</span>}<ThemeToggle /><Link to="/settings" aria-label="Profile settings" className="avatar">{initials || 'D'}</Link><SignOutButton /></div>
      </header>
      <main id="main-content" className="workspace" tabIndex={-1}><Outlet /><RecallaHost suspended={mobile} /></main>
    </div>
  </div>
}
