import { AGENTS, answerOf, inShort, verdictOf } from '../../agents'
import Icon from '../icons'
import { VERDICT_TONE } from './status'

const BAR = { low: 'bg-emerald-500', moderate: 'bg-amber-500', high: 'bg-red-500' }

// The answer first: one sentence, then the answer to each question. A card opens the reasons.
export default function VerdictCards({ verdicts, agents, openable, onOpen }) {
  const summary = inShort(verdicts)
  return (
    <section aria-label="Result" className="rounded-xl border border-slate-200 bg-white p-5 sm:p-6">
      {summary && <p className="max-w-3xl text-xl font-semibold leading-snug">{summary}</p>}
      <ul className={`grid gap-3 sm:grid-cols-2 lg:grid-cols-4 ${summary ? 'mt-5' : ''}`} aria-label="Agent verdicts">
        {agents.map((agent) => {
          const value = verdictOf(verdicts, agent)
          const score = agent === 'risk' ? verdicts.risk_score : null
          const canOpen = openable.includes(agent)
          return (
            <li key={agent}>
              <button type="button" disabled={!canOpen} onClick={() => onOpen(agent)}
                className="group flex h-full w-full flex-col rounded-lg border border-slate-200 p-4 text-left transition enabled:hover:border-brand-500 enabled:hover:bg-brand-50">
                <span className="flex items-center gap-2 text-sm text-slate-600"><Icon name={agent} className="h-5 w-5 text-brand-600" />{AGENTS[agent].question}</span>
                <span className={`mt-2 block text-xl font-semibold ${VERDICT_TONE[value] ?? 'text-slate-700'}`}>
                  {answerOf(verdicts, agent)}
                  {score != null && <span className="ml-2 text-sm font-normal text-slate-600">{score}/100</span>}
                </span>
                {score != null && (
                  <span aria-hidden="true" className="mt-2 block h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                    <span className={`block h-full rounded-full ${BAR[value] ?? 'bg-slate-400'}`} style={{ width: `${score}%` }} />
                  </span>
                )}
                {canOpen && <span className="mt-auto pt-3 text-sm font-medium text-brand-700 group-hover:underline">See why</span>}
              </button>
            </li>
          )
        })}
      </ul>
      <p className="mt-4 text-xs text-slate-500">Based on public data. It explains, it does not tell you to buy or sell.</p>
    </section>
  )
}
