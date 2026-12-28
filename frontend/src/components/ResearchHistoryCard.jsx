import { Link } from 'react-router-dom'

import { AGENT_KEYS, AGENTS, answerOf, verdictOf } from '../agents'
import { formatDateTime } from '../utils/format'
import Icon from './icons'
import Loading from './Loading'
import { TASK_STATUS, VERDICT_TONE } from './research/status'
import { Alert, Card } from './ui'

function RecentRun({ task }) {
  const complete = task.status === 'completed'
  return (
    <li>
      <Link to={`/research/${task.task_id}`} className="grid items-center gap-x-6 gap-y-3 py-4 transition hover:bg-brand-50 sm:px-3 lg:grid-cols-[minmax(0,1fr)_2fr_auto]">
        <span className="min-w-0">
          <span className="block truncate font-semibold">{task.company_name ?? task.ticker}</span>
          <span className="block text-xs text-slate-500">{task.ticker} · {formatDateTime(task.created_at)}</span>
          {!complete && <span className={`mt-1 inline-block rounded px-2 py-0.5 text-xs font-medium ${TASK_STATUS[task.status].style}`}>{TASK_STATUS[task.status].text}</span>}
        </span>
        <span className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-sm sm:grid-cols-4">
          {AGENT_KEYS.map((agent) => {
            const value = verdictOf(task, agent)
            return (
              <span key={agent} title={AGENTS[agent].question} className={`flex items-center gap-1.5 ${VERDICT_TONE[value] ?? 'text-slate-600'}`}>
                <Icon name={agent} className="h-4 w-4 text-slate-400" />
                <span className="sr-only">{AGENTS[agent].question} </span>
                {answerOf(task, agent)}
              </span>
            )
          })}
        </span>
        <span className="text-sm font-medium text-brand-700">Open</span>
      </Link>
    </li>
  )
}

// The latest runs on the dashboard. The page loads them, because the figures need them too.
export default function ResearchHistoryCard({ page, error }) {
  return (
    <Card title="Your latest reports">
      <Alert>{error}</Alert>
      {!page && !error && <Loading />}
      {page?.total === 0 && (
        <p className="text-sm text-slate-600">No reports yet. Press a company name above and your first one opens in a few seconds.</p>
      )}
      {page?.total > 0 && (
        <>
          <ul className="-mt-2 divide-y divide-slate-100" aria-label="Latest reports">
            {page.items.map((task) => <RecentRun key={task.task_id} task={task} />)}
          </ul>
          <p className="mt-3 text-sm">
            <Link to="/history" className="font-medium text-brand-700 hover:underline">Compare all reports in the history</Link>
          </p>
        </>
      )}
    </Card>
  )
}
