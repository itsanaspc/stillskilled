import { Activity, BarChart3, Building2, CalendarDays, ClipboardCheck, Crosshair, GraduationCap, Layers3, ShieldCheck, UserRound } from 'lucide-react'
import { Link } from 'react-router'
import { TrendChart } from '../components/Charts'
import { createDemo } from '../data/demo'
import { summaries, trend } from '../features/competency/metrics'

const sampleState = createDemo()
const sample = trend(sampleState, 7)
const highRisk = summaries(sampleState).filter((item) => item.risk === 'High').length
const features = [
  { icon: Crosshair, title: 'Know what needs attention', text: 'See which skills are due for a refresh using a clearly labelled practice-gap estimate.' },
  { icon: CalendarDays, title: 'Make practice routine', text: 'Find a short, targeted exercise and log practice as part of your day.' },
  { icon: ClipboardCheck, title: 'Measure demonstrated skills', text: 'Take demo assessments, review your answers and track scores over time.' },
  { icon: ShieldCheck, title: 'Build a competency passport', text: 'Bring assessment history, self-reported activity and certifications together.' },
]

export default function Landing() {
  return <>
    <section className="landing-hero">
      <div className="wrap hero-grid">
        <div className="hero-copy">
          <p className="eyebrow"><span /> Competency intelligence</p>
          <h1>Skills don’t disappear overnight.<br /><em>They decay unnoticed.</em></h1>
          <p>SkillExpiry helps people and teams notice practice gaps, refresh the skills they rely on and see how their competency changes over time.</p>
          <div className="hero-actions"><Link className="button primary" to="/dashboard">Explore personal demo</Link><Link className="button secondary" to="/organisation">View organisation preview</Link></div>
          <small>Account sign-in · Local workspace with simulated data</small>
        </div>
        <div className="hero-preview">
          <div className="preview-top"><Activity size={17} /><strong>Competency overview</strong><span className="badge neutral">Sample data</span></div>
          <div className="preview-content">
            <div className="preview-metrics"><div><span>Tracked skills</span><strong>{sampleState.skills.length}</strong></div><div><span>Average score</span><strong>{sample.at(-1)?.competency}%</strong></div><div><span>High risk</span><strong>{highRisk}</strong></div></div>
            <div className="preview-chart"><div><strong>Skill retention trend</strong><span>Last 7 weeks</span></div><TrendChart data={sample} /></div>
            <div className="preview-bottom"><span><i /> Latest assessment scores</span><span>Simulated evidence</span></div>
          </div>
        </div>
      </div>
    </section>
    <section className="wrap decay-strip">
      <div className="section-icon"><Layers3 /></div><div><h2>Build a clearer picture of skill decay</h2><p>Without regular practice, it can become harder to apply a skill fluently. SkillExpiry brings practice history and assessment results into one place, so you can decide what to revisit and check your progress.</p></div>
    </section>
    <section className="landing-section wrap" id="features">
      <p className="eyebrow">Core features</p><h2>Manage the skills you use.</h2>
      <div className="feature-grid">{features.map(({ icon: Icon, title, text }) => <article className="feature" key={title}><span className="section-icon"><Icon /></span><h3>{title}</h3><p>{text}</p></article>)}</div>
    </section>
    <section className="process-section" id="how-it-works"><div className="wrap landing-section process-grid">
      <div><p className="eyebrow">How it works</p><h2>Track, practise, assess.</h2><p>Use evidence from each step to decide where to spend your next practice session.</p><Link to="/skills" className="button secondary">Browse demo skills</Link></div>
      <ol className="process-list">
        <li><strong>Track the skills that matter</strong><p>Choose the capabilities you want to maintain and review their practice history.</p></li>
        <li><strong>Refresh skills regularly</strong><p>Follow practice recommendations and record the sessions you complete.</p></li>
        <li><strong>Review competency evidence</strong><p>Use assessment results to see where you’re improving and where you need more practice.</p></li>
      </ol>
    </div></section>
    <section className="wrap landing-section" id="use-cases"><p className="eyebrow">Use cases</p><h2>From personal growth to team readiness.</h2>
      <div className="use-grid">
        <article><UserRound /><h3>Individuals</h3><p>Keep technical skills current and build a portfolio of practice, assessment results and credentials.</p><Link to="/passport">Explore the competency passport</Link></article>
        <article><Building2 /><h3>Organisations</h3><p>Review the prototype competency matrix and identify departmental training priorities.</p><Link to="/organisation">Explore the organisation preview</Link></article>
        <article><GraduationCap /><h3>Education</h3><p>Explore how recurring assessments and practice logs could support ongoing learning.</p><Link to="/assessments">Explore demo assessments</Link></article>
      </div>
    </section>
    <section className="wrap landing-cta"><div><BarChart3 /><h2>See where your skills stand.</h2><p>Explore a sample workspace and try the full practice and assessment workflow.</p></div><Link className="button primary" to="/dashboard">Open demo workspace</Link></section>
  </>
}
