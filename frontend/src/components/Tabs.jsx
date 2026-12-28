import { useRef } from 'react'

import Icon from './icons'

const STEP = { ArrowRight: 1, ArrowLeft: -1 }

// A row of tabs. The arrow keys move between them, as in other applications.
export default function Tabs({ label, tabs, active, onChange }) {
  const listRef = useRef(null)

  function onKeyDown(event) {
    const step = STEP[event.key]
    if (!step) return
    event.preventDefault()
    const next = (tabs.findIndex((t) => t.key === active) + step + tabs.length) % tabs.length
    onChange(tabs[next].key)
    listRef.current.children[next].focus()
  }

  return (
    <div ref={listRef} role="tablist" aria-label={label} onKeyDown={onKeyDown}
      className="flex max-w-full gap-1 overflow-x-auto rounded-lg bg-slate-100 p-1 [scrollbar-width:none] text-sm">
      {tabs.map((t) => (
        <button key={t.key} role="tab" type="button" aria-selected={active === t.key} tabIndex={active === t.key ? 0 : -1}
          onClick={() => onChange(t.key)}
          className={`flex shrink-0 items-center gap-2 rounded-md px-4 py-1.5 transition ${active === t.key ? 'bg-white font-medium shadow-sm' : 'text-slate-600 hover:text-slate-900'}`}>
          {t.icon && <Icon name={t.icon} className="h-4 w-4" />}{t.label}
        </button>
      ))}
    </div>
  )
}
