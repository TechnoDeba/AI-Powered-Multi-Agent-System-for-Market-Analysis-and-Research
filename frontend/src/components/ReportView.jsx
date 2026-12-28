import { createContext, Fragment, useCallback, useContext, useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { ArrowDownToLine, BookOpen, ClipboardList, ExternalLink, Info, Quote } from 'lucide-react'
import { agentInfo } from '../agents'
import { Badge, ReportBadge, RouteChip } from './Badge'

// The consolidated research report (Module 8) in the browser: the same sections, labels and numbered sources as the
// Markdown / PDF / Excel downloads, read from the Report Generation Agent's stored output.

export const LABELS = {
  fact: { text: 'Fact', tone: 'neutral', title: 'Taken from the source (price history, company profile, statements, news), with its date' },
  calculated: { text: 'Calculated', tone: 'accent', title: 'Computed by code from those facts' },
  interpretation: { text: 'Automated interpretation', tone: 'warn', title: 'Levels, signals, sentiment and explanations from fixed rules or a trained model' },
}

export function LabelChip({ label }) {
  const l = LABELS[label] || LABELS.interpretation
  return <Badge tone={l.tone} size="xs" title={l.title}>{l.text}</Badge>
}

// The report's numbered sources by id, so a citation can show a preview without another request
const SourcesContext = createContext(null)
const CITE_CLS = 'mx-0.5 inline-flex rounded bg-white/[0.06] px-1 align-baseline font-mono text-[10.5px] text-orange-300 ring-1 ring-white/10 hover:bg-orange-500/20 focus-visible:outline-2 focus-visible:outline-orange-400'

function Cite({ id }) {
  const src = useContext(SourcesContext)?.[id]
  if (!src) {
    return <a href={`#src-${id}`} title={`Source ${id}`} className={CITE_CLS}>{id}</a>
  }
  return <CiteWithPreview id={id} src={src} />
}

const FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
const stamp = (v, n = 16) => (v ? v.slice(0, n).replace('T', ' ') : null)
const domainOf = (url) => {
  try {
    return new URL(url).hostname.replace(/^www\./, '')
  } catch {
    return null
  }
}

// [S5]: hover or keyboard focus shows a small preview of the source (tap on touch screens); a mouse click still jumps to Sources.
function CiteWithPreview({ id, src }) {
  const anchor = useRef(null)
  const pop = useRef(null)
  const timer = useRef(null)
  const touch = useRef(false)
  const quiet = useRef(false) // focus given back to the citation after Escape must not reopen the preview
  const [open, setOpen] = useState(false)
  const [pos, setPos] = useState(null)
  const uid = useId()

  const later = (fn, ms) => {
    clearTimeout(timer.current)
    timer.current = setTimeout(fn, ms)
  }
  const place = useCallback(() => {
    const r = anchor.current?.getBoundingClientRect()
    if (!r) return
    const vw = window.innerWidth
    const vh = window.innerHeight
    const width = Math.min(300, vw - 16)
    const height = pop.current?.offsetHeight || 190
    const left = Math.min(Math.max(8, r.left + r.width / 2 - width / 2), vw - width - 8)
    const below = r.bottom + 8 + height <= vh - 8 || r.top - 8 - height < 8
    const top = below ? Math.min(r.bottom + 6, vh - height - 8) : r.top - 6 - height
    setPos({ left, top: Math.max(8, top), width })
  }, [])

  useLayoutEffect(() => {
    if (open) place()
  }, [open, place])

  useEffect(() => {
    if (!open) return undefined
    const outside = (e) => {
      if (!anchor.current?.contains(e.target) && !pop.current?.contains(e.target)) setOpen(false)
    }
    window.addEventListener('scroll', place, { capture: true, passive: true })
    window.addEventListener('resize', place)
    document.addEventListener('pointerdown', outside)
    return () => {
      window.removeEventListener('scroll', place, { capture: true })
      window.removeEventListener('resize', place)
      document.removeEventListener('pointerdown', outside)
    }
  }, [open, place])

  useEffect(() => () => clearTimeout(timer.current), [])

  const close = (refocus) => {
    clearTimeout(timer.current)
    setOpen(false)
    setPos(null)
    if (refocus) {
      quiet.current = true
      anchor.current?.focus({ preventScroll: true })
    }
  }
  const stillInside = () => setTimeout(() => {
    const a = document.activeElement
    if (a !== anchor.current && !pop.current?.contains(a)) close(false)
  }, 0)
  // leaving the preview with Tab continues to whatever comes after the citation on the page
  const focusAfterAnchor = () => {
    const all = [...document.querySelectorAll(FOCUSABLE)].filter((el) => !pop.current?.contains(el) && el.getClientRects().length)
    const next = all[all.indexOf(anchor.current) + 1]
    close(false)
    next?.focus()
  }
  const onAnchorKey = (e) => {
    if (e.key === 'Escape' && open) {
      e.preventDefault()
      close(true)
    } else if (e.key === 'Tab' && !e.shiftKey && open) {
      const first = pop.current?.querySelector(FOCUSABLE)
      if (first) {
        e.preventDefault()
        first.focus()
      }
    }
  }
  const onPopKey = (e) => {
    if (e.key === 'Escape') {
      e.preventDefault()
      close(true)
    } else if (e.key === 'Tab') {
      const items = [...pop.current.querySelectorAll(FOCUSABLE)]
      if (!e.shiftKey && document.activeElement === items[items.length - 1]) {
        e.preventDefault()
        focusAfterAnchor()
      } else if (e.shiftKey && document.activeElement === items[0]) {
        e.preventDefault()
        anchor.current?.focus()
      }
    }
  }

  const when = src.published_at ? `Published ${stamp(src.published_at)}` : src.data_as_of ? `Data as of ${stamp(src.data_as_of, 10)}` : 'Date not given by the source'
  const domain = src.url ? domainOf(src.url) : null
  return (
    <>
      <a
        ref={anchor}
        href={`#src-${id}`}
        className={CITE_CLS}
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-controls={open ? uid : undefined}
        aria-describedby={open ? `${uid}-body` : undefined}
        onMouseEnter={() => { if (!touch.current) later(() => setOpen(true), 120) }}
        onMouseLeave={() => { if (!touch.current) later(() => close(false), 180) }}
        onFocus={() => {
          if (quiet.current) quiet.current = false
          else if (!touch.current) setOpen(true) // on a touch screen the tap itself (onClick) opens and closes the preview
        }}
        onBlur={stillInside}
        onPointerDown={(e) => { touch.current = e.pointerType === 'touch' }}
        onClick={(e) => {
          if (touch.current) { // touch: a tap opens (or closes) the preview; "Go to Sources" inside it jumps
            e.preventDefault()
            clearTimeout(timer.current)
            setOpen((o) => !o)
          } else {
            close(false)
          }
        }}
        onKeyDown={onAnchorKey}
      >
        {id}
      </a>
      {open && createPortal(
        <div
          ref={pop}
          id={uid}
          role="dialog"
          aria-labelledby={`${uid}-title`}
          aria-describedby={`${uid}-body`}
          onMouseEnter={() => clearTimeout(timer.current)}
          onMouseLeave={() => later(() => close(false), 180)}
          onBlur={stillInside}
          onKeyDown={onPopKey}
          className="fixed z-[70] rounded-xl border border-white/10 bg-ink-900/95 p-3 text-left shadow-2xl shadow-black/60 backdrop-blur-xl"
          style={{ left: pos?.left ?? 0, top: pos?.top ?? 0, width: pos?.width ?? 300, visibility: pos ? 'visible' : 'hidden' }}
        >
          <p id={`${uid}-title`} className="flex flex-wrap items-center gap-1.5">
            <span className="font-mono text-xs font-semibold text-orange-300">[{id}]</span>
            <Badge tone="muted" size="xs">{src.type_label}</Badge>
            {domain && <span className="truncate text-[11px] text-beige-500">{domain}</span>}
          </p>
          <div id={`${uid}-body`}>
            <p className="mt-1.5 line-clamp-3 text-[13px] font-medium leading-snug text-beige-50">{src.title}</p>
            {src.publisher && <p className="mt-0.5 text-xs text-beige-400">{src.publisher}</p>}
            <p className="tnum mt-1.5 text-[11px] text-beige-400">{when}</p>
            {src.retrieved_at && <p className="tnum text-[11px] text-beige-500">Retrieved {stamp(src.retrieved_at)} UTC</p>}
          </div>
          <div className="mt-2.5 flex flex-wrap gap-2">
            {src.url && (
              <a href={src.url} target="_blank" rel="noopener noreferrer" className="glass glass-dark inline-flex items-center gap-1 rounded-lg px-2 py-1 text-xs font-medium text-beige-100">
                <ExternalLink size={12} aria-hidden /> Open source
              </a>
            )}
            <a href={`#src-${id}`} onClick={() => close(false)} className="glass glass-orange inline-flex items-center gap-1 rounded-lg px-2 py-1 text-xs font-medium">
              <ArrowDownToLine size={12} aria-hidden /> Go to Sources
            </a>
          </div>
        </div>,
        document.body,
      )}
    </>
  )
}

// "by Risk analysis agent": who prepared a section (from the report payload); a click shows that agent on the agent map
export function AuthorPill({ authors, onAuthor }) {
  if (!authors?.length) return null
  const lead = authors[0]
  const Icon = agentInfo(lead.agent).icon
  const text = authors.map((a) => (a.ran ? a.name : `${a.name} · ${a.note || 'not run'}`)).join(' + ')
  const tip = authors.map((a) => `${a.name} - ${a.role_name}${a.note ? ` (${a.note})` : ''}`).join('; ')
  const ran = authors.some((a) => a.ran)
  return (
    <button
      type="button"
      onClick={() => onAuthor?.(lead.agent)}
      title={`${tip}. Click to show it on the agent map.`}
      aria-label={`Prepared by ${text}. ${tip}. Show on the agent map`}
      className={`inline-flex max-w-full items-center gap-1 rounded-full border px-2 py-0.5 text-[10.5px] font-medium normal-case tracking-normal transition hover:border-orange-400/70 hover:text-orange-200 ${ran ? 'border-orange-500/35 text-orange-300' : 'border-dashed border-white/15 text-beige-500'}`}
    >
      <Icon size={11} aria-hidden className="shrink-0" />
      <span className="truncate">by {text}</span>
    </button>
  )
}

// Inline markdown: **bold**, _italic_, [text](url), (https://...) links, and [S#] / [S#]-[S#] citations
const INLINE = /(\*\*[^*]+\*\*|(?<![\w])_[^_]+_(?![\w])|\[S\d+\]-\[S\d+\]|\[S\d+\]|\[[^\]]+\]\(https?:\/\/[^)\s]+\)|\(https?:\/\/[^)\s]+\)|https?:\/\/[^\s);]+)/g
export function Inline({ text }) {
  const parts = String(text).split(INLINE)
  return parts.map((p, i) => {
    if (!p) return null
    if (p.startsWith('**') && p.endsWith('**')) return <strong key={i} className="font-semibold text-beige-50"><Inline text={p.slice(2, -2)} /></strong>
    if (/^_[^_]+_$/.test(p)) return <em key={i} className="text-beige-300"><Inline text={p.slice(1, -1)} /></em>
    let m = /^\[S(\d+)\]-\[S(\d+)\]$/.exec(p)
    if (m) return <Fragment key={i}><Cite id={`S${m[1]}`} />–<Cite id={`S${m[2]}`} /></Fragment>
    m = /^\[(S\d+)\]$/.exec(p)
    if (m) return <Cite key={i} id={m[1]} />
    m = /^\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)$/.exec(p)
    if (m) return <a key={i} href={m[2]} target="_blank" rel="noreferrer" className="break-all text-orange-400 hover:underline">{m[1]}</a>
    m = /^\((https?:\/\/[^)\s]+)\)$/.exec(p)
    if (m) return <Fragment key={i}>(<a href={m[1]} target="_blank" rel="noreferrer" className="break-all text-orange-400 hover:underline">link<ExternalLink size={10} className="ml-0.5 inline" aria-hidden /></a>)</Fragment>
    if (/^https?:\/\//.test(p)) return <a key={i} href={p} target="_blank" rel="noreferrer" className="break-all text-orange-400 hover:underline">{p.replace(/^https?:\/\//, '').slice(0, 48)}</a>
    return <Fragment key={i}>{p}</Fragment>
  })
}

// Block markdown used by the report: paragraphs, bullet lists (with continuation lines) and tables
export function MiniMarkdown({ text }) {
  const lines = String(text).split('\n')
  const out = []
  let i = 0
  while (i < lines.length) {
    const line = lines[i]
    if (line.startsWith('|')) {
      const rows = []
      while (i < lines.length && lines[i].startsWith('|')) {
        if (!/^\|[\s:|-]+\|?$/.test(lines[i])) rows.push(lines[i].replace(/^\||\|$/g, '').split('|').map((c) => c.trim()))
        i++
      }
      const [head, ...body] = rows
      out.push(
        <div key={`t${i}`} className="my-2 overflow-x-auto rounded-lg ring-1 ring-white/[0.06]">
          <table className="tnum w-full text-left text-[13px]">
            <thead className="bg-white/[0.03] text-[11px] uppercase tracking-[0.06em] text-beige-400"><tr>{head.map((h, k) => <th key={k} className="px-3 py-2 font-medium">{h}</th>)}</tr></thead>
            <tbody>{body.map((r, k) => <tr key={k} className="border-t border-white/[0.05]">{r.map((c, j) => <td key={j} className={`px-3 py-1.5 ${j === 0 ? 'text-beige-200' : 'text-beige-300'} ${c === 'not provided by source' ? 'italic text-beige-500' : ''}`}><Inline text={c} /></td>)}</tr>)}</tbody>
          </table>
        </div>,
      )
      continue
    }
    if (line.startsWith('- ')) {
      const items = []
      while (i < lines.length && (lines[i].startsWith('- ') || (lines[i].startsWith('  ') && items.length))) {
        if (lines[i].startsWith('- ')) items.push([lines[i].slice(2)])
        else items[items.length - 1].push(lines[i].trim())
        i++
      }
      out.push(
        <ul key={`u${i}`} className="my-2 list-disc space-y-1.5 pl-5 text-sm text-beige-300 marker:text-beige-600">
          {items.map((it, k) => <li key={k}>{it.map((t, j) => <span key={j} className={j ? 'mt-0.5 block text-[13px] text-beige-400' : ''}><Inline text={t} /></span>)}</li>)}
        </ul>,
      )
      continue
    }
    if (line.trim()) {
      const para = []
      while (i < lines.length && lines[i].trim() && !lines[i].startsWith('|') && !lines[i].startsWith('- ')) para.push(lines[i++])
      out.push(<p key={`p${i}`} className="my-1.5 text-sm leading-relaxed text-beige-300"><Inline text={para.join(' ')} /></p>)
      continue
    }
    i++
  }
  return out
}

function Block({ b }) {
  const inline = (b.text.match(/\[S\d+\]/g) || []).length > 0
  return (
    <div className="mt-3">
      {b.heading && <h4 className="mb-1.5 text-sm font-semibold text-beige-100">{b.heading}</h4>}
      <div className="rounded-xl border-l-2 border-white/[0.08] pl-3">
        <div className="mb-1 flex flex-wrap items-center gap-1.5">
          <LabelChip label={b.label} />
          {!inline && b.citations.length > 0 && <span className="text-[11px] text-beige-500">sources</span>}
          {!inline && b.citations.slice(0, 12).map((c) => <Cite key={c} id={c} />)}
          {!inline && b.citations.length > 12 && <span className="text-[11px] text-beige-500">+{b.citations.length - 12} more</span>}
          {inline && <span className="text-[11px] text-beige-500">source given on each line</span>}
        </div>
        <MiniMarkdown text={b.text} />
      </div>
    </div>
  )
}

export const sectionAnchor = (id) => `report-${id}`

export function ReportSummary({ report, onAuthor }) {
  const sources = useMemo(() => Object.fromEntries((report.sources || []).map((s) => [s.id, s])), [report])
  return (
    <SourcesContext.Provider value={sources}>
    <section id={sectionAnchor('summary')} className="panel scroll-mt-32 p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.14em] text-beige-300"><ClipboardList size={14} className="text-orange-400" />Executive summary</h2>
          <AuthorPill authors={report.summary_authors} onAuthor={onAuthor} />
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <RouteChip mode={report.mode} scope={report.scope} />
          <ReportBadge status={report.report_status} />
        </div>
      </div>
      <p className="mt-2 text-sm text-beige-400">{report.scope}{report.report_note && report.report_note !== report.report_status ? ` · ${report.report_note}` : ''}</p>
      {report.executive_summary.length === 0 ? (
        <p className="mt-4 text-sm text-beige-500">No findings could be summarised: the requested analyses did not produce results.</p>
      ) : (
        <ul className="mt-4 grid gap-2 md:grid-cols-2">
          {report.executive_summary.map((f, k) => (
            <li key={k} className="rounded-xl bg-white/[0.02] px-3.5 py-3 ring-1 ring-white/[0.05]">
              <div className="mb-1 flex flex-wrap items-center gap-1.5">
                <span className="text-[11px] font-semibold uppercase tracking-[0.08em] text-beige-500">{f.topic}</span>
                <LabelChip label={f.label} />
                {f.citations.slice(0, 6).map((c) => <Cite key={c} id={c} />)}
                {f.citations.length > 6 && <span className="text-[11px] text-beige-500">+{f.citations.length - 6}</span>}
              </div>
              <p className="tnum text-sm text-beige-100">{f.text}</p>
            </li>
          ))}
        </ul>
      )}
    </section>
    </SourcesContext.Provider>
  )
}

export function Legend() {
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-xl border border-white/[0.06] bg-white/[0.02] px-4 py-3 text-xs text-beige-400">
      <Info size={14} className="text-orange-400" aria-hidden />
      <span className="font-medium text-beige-200">How to read this report:</span>
      {Object.entries(LABELS).map(([k, l]) => <span key={k} className="inline-flex items-center gap-1.5"><LabelChip label={k} /> {l.title.toLowerCase()}</span>)}
      <span className="inline-flex items-center gap-1.5"><Cite id="S1" /> a citation: it points to the numbered list of sources at the end</span>
    </div>
  )
}

export default function ReportView({ report, onAuthor }) {
  const sections = report.sections
  const sources = useMemo(() => Object.fromEntries((report.sources || []).map((s) => [s.id, s])), [report])
  return (
    <SourcesContext.Provider value={sources}>
    <div className="space-y-6">
      <Legend />
      {sections.map((s) => (
        <section key={s.id} id={sectionAnchor(s.id)} className="panel scroll-mt-32 p-5">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.14em] text-beige-200"><span className="h-3 w-1 rounded-full bg-orange-500" />{s.title}</h2>
            <AuthorPill authors={s.authors} onAuthor={onAuthor} />
            {s.role === 'supporting' && <Badge tone="muted" size="xs">Supporting</Badge>}
            {s.status === 'not_requested' && <Badge tone="muted" size="xs">Not requested</Badge>}
            {s.status === 'unavailable' && <Badge tone="down" size="xs">Unavailable</Badge>}
          </div>
          {s.status !== 'present' ? (
            <p className="mt-3 text-sm text-beige-400">{s.reason}</p>
          ) : (
            <>
              {s.reason && <p className="mt-2 text-sm text-beige-400">{s.reason}</p>}
              {s.blocks.map((b, k) => <Block key={k} b={b} />)}
              {s.id === 'limitations' && (
                <p className="mt-4 text-sm text-beige-300"><strong className="text-beige-50">Not investment advice.</strong> This report describes historical and reported data; it does not recommend buying or selling any security.</p>
              )}
            </>
          )}
        </section>
      ))}
      <section id={sectionAnchor('sources')} className="panel scroll-mt-32 p-5">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.14em] text-beige-200"><BookOpen size={14} className="text-orange-400" />Sources</h2>
          <AuthorPill authors={report.sources_authors} onAuthor={onAuthor} />
        </div>
        <p className="mt-2 text-xs text-beige-500">Published = when the article or release came out; data as of = the last date the data covers; retrieved = when StockIT fetched it.</p>
        <ol className="mt-3 space-y-2">
          {report.sources.map((s) => (
            <li key={s.id} id={`src-${s.id}`} className="scroll-mt-32 rounded-lg px-2 py-1.5 text-sm target:bg-orange-500/10 target:ring-1 target:ring-orange-500/30">
              <div className="flex flex-wrap items-baseline gap-2">
                <span className="font-mono text-xs font-semibold text-orange-300">[{s.id}]</span>
                <Badge tone="muted" size="xs">{s.type_label}</Badge>
                {s.url ? <a href={s.url} target="_blank" rel="noreferrer" className="text-beige-100 hover:text-orange-300 hover:underline">{s.title}<ExternalLink size={11} className="ml-1 inline" aria-hidden /></a> : <span className="text-beige-100">{s.title}</span>}
                {s.publisher && <span className="text-xs text-beige-400">{s.publisher}</span>}
              </div>
              <div className="tnum mt-0.5 flex flex-wrap gap-x-3 pl-9 text-[11px] text-beige-500">
                {s.published_at && <span>published {s.published_at.slice(0, 16).replace('T', ' ')}</span>}
                {s.data_as_of && <span>data as of {s.data_as_of.slice(0, 10)}</span>}
                {s.retrieved_at && <span>retrieved {s.retrieved_at.slice(0, 16).replace('T', ' ')} UTC</span>}
                {s.content_hash && <span title={s.content_hash} className="font-mono"><Quote size={9} className="mr-0.5 inline" aria-hidden />sha256 {s.content_hash.slice(0, 12)}…</span>}
              </div>
            </li>
          ))}
          {report.sources.length === 0 && <li className="text-sm text-beige-500">No sources were stored.</li>}
        </ol>
      </section>
    </div>
    </SourcesContext.Provider>
  )
}
