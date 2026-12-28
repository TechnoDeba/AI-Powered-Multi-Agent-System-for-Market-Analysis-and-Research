import { VERDICT_TONE } from './status'

const LABELS = { fundamental: 'Fundamentals', technical: 'Price trend', news: 'News', risk: 'Risk' }
const BAR = { low: 'bg-emerald-500', moderate: 'bg-amber-500', high: 'bg-red-500' }

// What each agent concluded, at a glance. A card opens the full analysis.
export default function VerdictCards({ verdicts, agents, openable, onOpen }) {
  return (
    <ul className="grid grid-cols-2 gap-3 lg:grid-cols-4" aria-label="Agent verdicts">
      {agents.map((agent) => {
        const value = agent === 'risk' ? verdicts.risk_level : verdicts[agent]
        const score = agent === 'risk' ? verdicts.risk_score : null
        return (
          <li key={agent}>
            <button type="button" disabled={!openable.includes(agent)} onClick={() => onOpen(agent)}
              className="flex h-full w-full flex-col rounded-xl border border-slate-200 bg-white px-4 py-3 text-left shadow-sm transition enabled:hover:-translate-y-0.5 enabled:hover:border-indigo-300 enabled:hover:shadow-md">
              <span className="block text-xs text-slate-500">{LABELS[agent]}</span>
              <span className={`mt-1 block text-lg font-semibold first-letter:uppercase ${VERDICT_TONE[value] ?? 'text-slate-600'}`}>
                {value?.replaceAll('_', ' ') ?? 'not available'}
                {score != null && <span className="ml-2 text-sm font-normal text-slate-500">{score}/100</span>}
              </span>
              {score != null && (
                <span aria-hidden="true" className="mt-2 block h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                  <span className={`block h-full rounded-full ${BAR[value] ?? 'bg-slate-400'}`} style={{ width: `${score}%` }} />
                </span>
              )}
            </button>
          </li>
        )
      })}
    </ul>
  )
}
