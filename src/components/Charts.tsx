import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Empty } from './UI'
import { riskColors, risks } from '../features/competency/metrics'
import type { Risk } from '../types/domain'

const tooltipStyle = { background: 'var(--panel)', color: 'var(--text)', border: '1px solid var(--border)', borderRadius: 8 }
const axis = { fill: 'var(--muted)', fontSize: 12 }

interface Point { date: string; [key: string]: string | number | null }

export function TrendChart({ data, field = 'competency', label = 'Competency', percent = true, scale100 = percent, bars = false }: {
  data: Point[]; field?: string; label?: string; percent?: boolean; scale100?: boolean; bars?: boolean
}) {
  if (!data.some((point) => typeof point[field] === 'number')) return <Empty title="No assessment evidence in this period" />
  const tick = (value: number) => percent ? value + '%' : String(value)
  const x = <XAxis dataKey="date" axisLine={false} tickLine={false} tick={axis} tickMargin={10} minTickGap={24} />
  const y = <YAxis axisLine={false} tickLine={false} tick={axis} width={42} domain={scale100 ? [0, 100] : [0, 'auto']} tickFormatter={tick} allowDecimals={false} />
  const grid = <CartesianGrid vertical={false} stroke="var(--border)" strokeDasharray="4 4" />
  const tooltip = <Tooltip contentStyle={tooltipStyle} itemStyle={{ color: 'var(--text)' }} formatter={(value) => [typeof value === 'number' ? tick(value) : '—', label]} />
  return <div className="chart" aria-label={label}>
    <ResponsiveContainer width="100%" height="100%" minWidth={0} initialDimension={{ width: 500, height: 230 }}>
      {bars ? <BarChart data={data} margin={{ top: 8, right: 10, bottom: 4, left: 0 }}>
        {grid}{x}{y}{tooltip}<Bar dataKey={field} fill="var(--green)" radius={[4, 4, 0, 0]} maxBarSize={36} isAnimationActive={false} />
      </BarChart> : <AreaChart data={data} margin={{ top: 8, right: 12, bottom: 4, left: 0 }}>
        {grid}{x}{y}{tooltip}<Area type="monotone" dataKey={field} stroke="var(--green)" fill="var(--green)" fillOpacity={0.12} strokeWidth={2.5} dot={{ r: 3, fill: 'var(--panel)', strokeWidth: 2 }} activeDot={{ r: 5 }} isAnimationActive={false} />
      </AreaChart>}
    </ResponsiveContainer>
  </div>
}

export function RiskChart({ items }: { items: { risk: Risk | null }[] }) {
  const segments = risks.map((risk) => ({ name: String(risk), value: items.filter((item) => item.risk === risk).length, color: riskColors[risk] }))
  const unknown = items.filter((item) => !item.risk).length
  if (unknown) segments.push({ name: 'Insufficient data', value: unknown, color: 'var(--muted)' })
  if (!items.length) return <Empty title="Track a skill to see its risk" />
  return <>
    <div className="donut">
      <ResponsiveContainer width="100%" height="100%" minWidth={0} initialDimension={{ width: 220, height: 178 }}>
        <PieChart><Pie data={segments} dataKey="value" nameKey="name" innerRadius={55} outerRadius={75} startAngle={90} endAngle={-270} stroke="var(--panel)" strokeWidth={3} isAnimationActive={false}>
          {segments.map((item) => <Cell key={item.name} fill={item.color} />)}
        </Pie><Tooltip contentStyle={tooltipStyle} itemStyle={{ color: 'var(--text)' }} /></PieChart>
      </ResponsiveContainer>
      <div className="donut-label"><strong>{items.length}</strong><span>Tracked skills</span></div>
    </div>
    <ul className="legend">{segments.map((item) => <li key={item.name}><span className="legend-dot" style={{ background: item.color }} /><span>{item.name}{item.name === 'Insufficient data' ? '' : ' risk'}</span><strong>{item.value}</strong></li>)}</ul>
  </>
}
