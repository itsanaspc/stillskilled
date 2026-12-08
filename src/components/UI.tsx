import { useEffect, useRef, type ReactNode } from 'react'
import { CircleHelp, Inbox, Moon, Sun, X, type LucideIcon } from 'lucide-react'
import { Link } from 'react-router'
import { brand } from '../config/brand'
import { useDemo, useDemoAction } from '../hooks/useDemo'
import type { Risk } from '../types/domain'

export function Brand({ onNavigate }: { onNavigate?: () => void } = {}) {
  return <Link className="brand" to="/" aria-label={brand.name + ' home'} onClick={onNavigate}>
    <img className="brand-icon" src={brand.logos.icon} width="36" height="36" alt="" />
    <span>
      <img className="brand-wordmark brand-wordmark-light" src={brand.logos.wordmarkLight} width="114" height="30" alt="" />
      <img className="brand-wordmark brand-wordmark-dark" src={brand.logos.wordmarkDark} width="114" height="30" alt="" />
    </span>
  </Link>
}

export function ThemeToggle() {
  const { resolvedTheme } = useDemo()
  const { run, error } = useDemoAction()
  const dark = resolvedTheme === 'dark'
  return <div className="theme-control">
    <button type="button" className="icon-button" aria-label={'Switch to ' + (dark ? 'light' : 'dark') + ' theme'}
      onClick={() => void run({ type: 'preferences', preferences: { theme: dark ? 'light' : 'dark' } })}>{dark ? <Sun /> : <Moon />}</button>
    {error && <span className="theme-error" role="alert">{error}</span>}
  </div>
}

export function PageHeader({ title, description, action }: { title: string; description: string; action?: ReactNode }) {
  return <header className="page-heading"><div><h1>{title}</h1><p>{description}</p></div>{action && <div className="page-actions">{action}</div>}</header>
}

export function Panel({ title, description, action, children, className = '' }: { title: string; description?: string; action?: ReactNode; children: ReactNode; className?: string }) {
  return <section className={'panel ' + className}>
    <header className="panel-heading"><div><h2>{title}</h2>{description && <p>{description}</p>}</div>{action}</header>
    {children}
  </section>
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return <div className="empty"><Inbox aria-hidden="true" /><strong>{title}</strong>{children && <div>{children}</div>}</div>
}

export function RiskBadge({ risk }: { risk: Risk | null }) {
  return <span className={'badge ' + (risk?.toLowerCase() ?? 'neutral')}>{risk ?? 'Insufficient data'}</span>
}

export function DemoNote({ children }: { children: ReactNode }) {
  return <div className="demo-note"><CircleHelp size={17} aria-hidden="true" /><p>{children}</p></div>
}

export function Metric({ icon: Icon, title, value, caption, tone = 'green' }: { icon: LucideIcon; title: string; value: ReactNode; caption: string; tone?: string }) {
  return <article className="metric"><span className={'metric-icon ' + tone}><Icon size={19} aria-hidden="true" /></span>
    <p>{title}</p><strong>{value}</strong><small>{caption}</small></article>
}

export function Dialog({ title, children, onClose, className = '' }: { title: string; children: ReactNode; onClose(): void; className?: string }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const dialog = ref.current
    const opener = document.activeElement
    dialog?.showModal()
    return () => {
      dialog?.close()
      if (opener instanceof HTMLElement && opener.isConnected) opener.focus()
    }
  }, [])
  return <dialog ref={ref} className={'dialog ' + className} aria-label={title} onCancel={(event) => { event.preventDefault(); onClose() }}>
    <header><h2>{title}</h2><button type="button" className="icon-button" aria-label="Close dialog" onClick={onClose}><X /></button></header>
    {children}
  </dialog>
}

export function FormError({ error }: { error: string }) {
  return error ? <p className="form-error" role="alert">{error}</p> : null
}
