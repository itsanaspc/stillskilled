import { Link, Outlet } from 'react-router'
import { Brand } from '../components/UI'
import { PublicThemeToggle } from '../components/PublicThemeToggle'

export function PublicLayout() {
  return <div className="public-shell">
    <a className="skip" href="#public-content">Skip to content</a>
    <header className="public-nav wrap">
      <Brand />
      <nav aria-label="Product"><Link to="/#features">Features</Link><Link to="/#how-it-works">How it works</Link><Link to="/#use-cases">Use cases</Link><Link className="mobile-login" to="/login">Log in</Link></nav>
      <div className="public-actions"><PublicThemeToggle /><Link className="login-link" to="/login">Log in</Link><Link className="button primary compact" to="/dashboard">Open workspace</Link></div>
    </header>
    <main id="public-content"><Outlet /></main>
    <footer className="public-footer"><div className="wrap footer-grid">
      <div><Brand /><p>Keep practical skills current with regular practice and assessment evidence.</p></div>
      <div><strong>Product</strong><Link to="/dashboard">Personal workspace</Link><Link to="/organisation">Organisation preview</Link></div>
      <div><strong>Demo access</strong><Link to="/login">Log in</Link><Link to="/register">Create account</Link></div>
    </div><div className="wrap footer-bottom"><span>© {new Date().getFullYear()} SkillExpiry</span><span>Phase 3 · Skills and practice</span></div></footer>
  </div>
}
