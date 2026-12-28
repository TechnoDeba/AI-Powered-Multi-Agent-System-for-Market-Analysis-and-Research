import { useEffect, useState } from 'react'

import { isActive } from '../../hooks/useResearchTask'
import { Card } from '../ui'
import { AGENTS } from '../../agents'
import Icon from '../icons'
import { AGENT_NAMES } from './status'

const MARK = {
  success: { sign: '✓', style: 'bg-emerald-100 text-emerald-700', text: 'done' },
  unavailable: { sign: '–', style: 'bg-amber-100 text-amber-800', text: 'no data available' },
  failed: { sign: '✕', style: 'bg-red-100 text-red-700', text: 'failed' },
  waiting: { sign: '…', style: 'bg-blue-100 text-blue-700 animate-pulse', text: 'working' },
  blocked: { sign: '…', style: 'bg-slate-100 text-slate-500', text: 'waiting for the other analyses' },
}

const LOG_STYLE = { info: 'text-slate-600', warning: 'text-amber-700', error: 'text-red-700' }

// Shown while the agents work: how many have finished and how long it has taken.
function LiveProgress({ done, total, startedAt }) {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [])
  const seconds = Math.max(0, Math.round((now - new Date(startedAt).getTime()) / 1000))
  return (
    <div className="mb-4">
      <p className="mb-1.5 flex justify-between text-sm text-slate-600">
        <span>{done} of {total} agents finished</span><span className="tabular-nums">{seconds} s</span>
      </p>
      <div role="progressbar" aria-label="Research progress" aria-valuemin={0} aria-valuemax={total} aria-valuenow={done}
        className="h-2 overflow-hidden rounded-full bg-slate-100">
        <div className="h-full rounded-full bg-brand-600 transition-all duration-500" style={{ width: `${Math.max(5, (done / total) * 100)}%` }} />
      </div>
    </div>
  )
}

export default function ProgressCard({ task }) {
  const steps = task.trace?.plan?.length
    ? task.trace.plan
    : task.pending_agents.map((agent) => ({ agent, purpose: '', depends_on: [] }))
  const runs = Object.fromEntries(task.agents.map((run) => [run.agent, run]))
  const active = isActive(task)
  const finished = task.agents.filter((run) => run.status !== 'failed').length

  return (
    <Card title={active ? 'Four agents are looking for answers' : 'How the research ran'}
      description={active ? 'Each one answers a different question. The page updates by itself.' : 'Planned and checked by the Supervisor. Fundamental, technical and news run at the same time; risk uses their results.'}>
      {active && <LiveProgress done={finished} total={steps.length} startedAt={task.created_at} />}
      <ol className="divide-y divide-slate-100" aria-label="Agent progress">
        {steps.map((step) => {
          const run = runs[step.agent]
          // While the task is active, a failed agent is about to be tried again.
          const unfinished = !run || (active && run.status === 'failed')
          const blocked = !run && step.depends_on.some((agent) => !runs[agent] || runs[agent].status === 'failed')
          const key = !unfinished ? run.status : !active ? 'failed' : blocked ? 'blocked' : 'waiting'
          const mark = MARK[key]
          return (
            <li key={step.agent} className="flex gap-3 py-3">
              <span aria-hidden="true" className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-sm font-bold ${mark.style}`}>{mark.sign}</span>
              <div className="min-w-0 text-sm">
                <p>
                  <Icon name={step.agent} className="mr-1.5 inline h-4 w-4 text-brand-600" />
                  <span className="font-medium">{active ? AGENTS[step.agent].question : AGENT_NAMES[step.agent]}</span>
                  <span className="ml-2 text-slate-500">
                    {mark.text}
                    {run && ` · ${run.seconds.toFixed(1)} s`}
                    {run?.attempts > 1 && ` · ${run.attempts} attempts`}
                  </span>
                </p>
                <p className="text-slate-600">{run?.error ?? run?.summary ?? step.purpose}</p>
              </div>
            </li>
          )
        })}
      </ol>

      {task.trace && (
        <details className="mt-3 text-sm">
          <summary className="cursor-pointer select-none text-slate-600">Supervisor log ({task.trace.events.length} steps)</summary>
          <ol className="mt-2 space-y-1 font-mono text-xs" aria-label="Supervisor log">
            {task.trace.events.map((e, i) => (
              <li key={i} className={LOG_STYLE[e.level]}>
                {new Date(e.at).toLocaleTimeString()} <span className="font-semibold">{e.node}</span> {e.message}
              </li>
            ))}
          </ol>
        </details>
      )}
    </Card>
  )
}
