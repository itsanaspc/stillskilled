import { Activity, BarChart3, Building2, CalendarDays, ClipboardCheck, Crosshair, GraduationCap, Layers3, ShieldCheck, UserRound } from 'lucide-react'
import { Link } from 'react-router'
import { TrendChart } from '../components/Charts'
import { brandCopy } from '../config/brandCopy'
import { createDemo } from '../data/demo'
import { trend } from '../features/competency/metrics'
import { formatMinutes } from '../features/workspace/display'

const sampleState = createDemo()
const sample = trend(sampleState, 7)
const sampleMinutes = sampleState.practice.reduce((total, session) => total + session.minutes, 0)
const features = [
  { icon: Crosshair, title: 'See what you haven’t practised', text: 'Review your recorded activity and find tracked skills with no practice logged yet.' },
  { icon: CalendarDays, title: 'Make practice routine', text: 'Find a short, targeted exercise and log practice as part of your day.' },
  { icon: ClipboardCheck, title: 'Assess specific skills', text: 'Take timed assessments and review server-graded results with question-level feedback.' },
  { icon: ShieldCheck, title: 'Build a competency passport', text: 'Review your tracked skills, self-reported proficiency, and dated evidence.' },
]

export default function Landing() {
  return <>
    <section className="landing-hero">
      <div className="wrap hero-grid">
        <div className="hero-copy">
          <p className="eyebrow"><span /> Competency intelligence</p>
          <h1>{brandCopy.taglineLines[0]}<br /> <em>{brandCopy.taglineLines[1]}</em></h1>
          <p>{brandCopy.currentDescription}</p>
          <div className="hero-actions"><Link className="button primary" to="/dashboard">Open personal workspace</Link><Link className="button secondary" to="/organisation">Open organisation workspace</Link></div>
          <small>Saved skills and practice · Server-graded assessments</small>
        </div>
        <div className="hero-preview">
          <div className="preview-top"><Activity size={17} /><strong>Practice overview</strong><span className="badge neutral">Sample data</span></div>
          <div className="preview-content">
            <div className="preview-metrics"><div><span>Tracked skills</span><strong>{sampleState.skills.length}</strong></div><div><span>Practice time</span><strong>{formatMinutes(sampleMinutes)}</strong></div><div><span>Sessions</span><strong>{sampleState.practice.length}</strong></div></div>
            <div className="preview-chart"><div><strong>Weekly practice</strong><span>Last 7 weeks</span></div><TrendChart data={sample} field="minutes" label="Practice minutes" percent={false} bars /></div>
            <div className="preview-bottom"><span><i /> Minutes practised</span><span>Illustrative workspace</span></div>
          </div>
        </div>
      </div>
    </section>
    <section className="wrap decay-strip">
      <div className="section-icon"><Layers3 /></div><div><h2>Make practice gaps visible</h2><p>See when you last practised each skill, record what you worked on, and decide what to revisit next.</p></div>
    </section>
    <section className="landing-section wrap" id="features">
      <p className="eyebrow">Core features</p><h2>Manage the skills you use.</h2>
      <div className="feature-grid">{features.map(({ icon: Icon, title, text }) => <article className="feature" key={title}><span className="section-icon"><Icon /></span><h3>{title}</h3><p>{text}</p></article>)}</div>
    </section>
    <section className="process-section" id="how-it-works"><div className="wrap landing-section process-grid">
    <div><p className="eyebrow">How it works</p><h2>{brandCopy.secondaryTagline}</h2><p>Use your practice history and self-reported evidence to plan your next session.</p><Link to="/skills" className="button secondary">Browse the skill catalogue</Link></div>
      <ol className="process-list">
        <li><strong>Track the skills that matter</strong><p>Choose the capabilities you want to maintain and review their practice history.</p></li>
        <li><strong>Refresh skills regularly</strong><p>Choose an exercise idea or your own activity and record the session you complete.</p></li>
        <li><strong>Review competency evidence</strong><p>Record what you can do and revisit your dated self-reports as your skills develop.</p></li>
      </ol>
    </div></section>
    <section className="wrap landing-section" id="use-cases"><p className="eyebrow">Use cases</p><h2>From personal growth to team readiness.</h2>
      <div className="use-grid">
        <article><UserRound /><h3>Individuals</h3><p>Keep technical skills current and build a portfolio of practice and self-reported evidence.</p><Link to="/passport">Explore the competency passport</Link></article>
        <article><Building2 /><h3>Organisations</h3><p>Define team competencies, review shared assessment evidence and plan learning priorities.</p><Link to="/organisation">Explore organisation workspaces</Link></article>
        <article><GraduationCap /><h3>Education</h3><p>Explore how recurring assessments and practice logs could support ongoing learning.</p><Link to="/assessments/demo">Explore demo assessments</Link></article>
      </div>
    </section>
    <section className="wrap landing-cta"><div><BarChart3 /><h2>See where your skills stand.</h2><p>Track your skills, record practice, and take an assessment.</p></div><Link className="button primary" to="/dashboard">Open your workspace</Link></section>
  </>
}
