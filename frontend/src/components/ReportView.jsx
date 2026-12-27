import { useState } from 'react'
import { Download, ExternalLink } from 'lucide-react'
import { PriceChart } from './TechCharts.jsx'
import { Drawdown, Fan } from './RiskCharts.jsx'
import { Timeline } from './NewsCharts.jsx'

const KIND = { fact: ['Fact', '#2430D6'], metric: ['Calculated', '#1E7F55'], ai: ['AI interpretation', '#B26A00'] }
const AFTER = { technical: ['price'], risk: ['drawdown', 'fan'], news: ['sentiment'] }

function Chart({ id, ch }) {
  if (id === 'price' && ch.technical) return <Fig t="Price and moving averages (calculated from daily prices)"><PriceChart c={ch.technical} show={{ sma50: true, sma200: true }} /></Fig>
  if (id === 'drawdown' && ch.risk) return <Fig t="Drawdown from the previous peak, 1 year (calculated)"><Drawdown s={ch.risk} /></Fig>
  if (id === 'fan' && ch.fan) return <Fig t="Simulated 3-month price range, base case (simulation, not a forecast)"><Fan fan={ch.fan} /></Fig>
  if (id === 'sentiment' && ch.sentiment?.length) return <Fig t="News sentiment by day (AI interpretation of headlines)"><Timeline data={ch.sentiment} /></Fig>
  return null
}
const Fig = ({ t, children }) => <figure className="my-4 max-w-3xl"><figcaption className="mb-1 text-sm font-medium">{t}</figcaption>{children}</figure>

function Item({ it }) {
  if (it.kind === 'note') return <li className="text-sm text-mute">{it.text}</li>
  const [label, color] = KIND[it.kind], s = it.source
  return (
    <li className="py-2">
      <span className="mr-2 inline-block border px-1.5 py-px align-middle text-[11px] font-bold uppercase tracking-wide" style={{ color, borderColor: color }}>{label}</span>
      <span>{it.text}</span>
      {it.basis && it.basis !== 'calculated from the data above' && <span className="ml-1 text-xs text-mute">(basis: {it.basis})</span>}
      {s && <span className="ml-1 text-xs text-mute">· source: {s.url ? <a href={s.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-0.5 underline">{s.name}<ExternalLink size={11} /></a> : s.name}{s.timestamp ? `, ${s.timestamp}` : ''}</span>}
    </li>
  )
}

export default function ReportView({ rep, runId }) {
  const [show, setShow] = useState({ fact: true, metric: true, ai: true })
  const ch = rep.charts || {}
  return (
    <div>
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <a href={`/api/supervisor/${runId}/report.pdf`} className="btn-cobalt btn-sm inline-flex items-center gap-2"><Download size={15} /> Download PDF</a>
        <a href={`/api/supervisor/${runId}/report.md`} className="btn-line btn-sm inline-flex items-center gap-2"><Download size={15} /> Download Markdown</a>
        <span className="text-sm text-mute">Generated {rep.generated_at.replace('T', ' ')} · data up to {rep.data_as_of}</span>
      </div>
      <div className="mb-8 border border-line p-3">
        <p className="mb-2 text-sm font-semibold">How to read this report. Click to show or hide each kind of statement:</p>
        <div className="space-y-2">{Object.entries(KIND).map(([k, [label, color]]) => (
          <label key={k} className="flex cursor-pointer items-start gap-2 text-sm"><input type="checkbox" checked={show[k]} onChange={() => setShow({ ...show, [k]: !show[k] })} className="mt-1" />
            <span><b style={{ color }}>{label}</b>: {rep.legend[k].split(': ').slice(1).join(': ')}</span></label>))}</div>
      </div>
      <div className="space-y-10">
        {rep.sections.map((s) => (
          <section key={s.id}>
            <h3 className="mb-2 border-b border-ink pb-1 text-xl font-semibold tracking-tight">{s.title}</h3>
            <ul className="max-w-4xl divide-y divide-line">{s.items.filter((i) => i.kind === 'note' || show[i.kind]).map((it, i) => <Item key={i} it={it} />)}</ul>
            {(AFTER[s.id] || []).map((id) => <Chart key={id} id={id} ch={ch} />)}
          </section>))}
      </div>
    </div>
  )
}
