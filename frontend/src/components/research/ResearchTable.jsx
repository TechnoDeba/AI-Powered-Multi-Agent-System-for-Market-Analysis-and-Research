import { Link } from 'react-router-dom'

import { useReportDownload } from '../../hooks/useReportDownload'
import { formatDateTime } from '../../utils/format'
import { Alert } from '../ui'
import { TASK_STATUS } from './status'

const GOOD = 'text-emerald-700'
const BAD = 'text-red-700'
const MIDDLE = 'text-amber-700'
const TONE = {
  strong: GOOD, upward: GOOD, positive: GOOD, low: GOOD,
  weak: BAD, downward: BAD, negative: BAD, high: BAD,
  mixed: MIDDLE, moderate: MIDDLE,
}

function Verdict({ value, extra }) {
  if (!value) return <span className="text-slate-400">–</span>
  return <span className={TONE[value] ?? 'text-slate-600'}>{value.replaceAll('_', ' ')}{extra}</span>
}

const HEADINGS = ['Stock', 'Status', 'Fundamentals', 'Trend', 'News', 'Risk', 'Requested', 'Export']

// Research runs with the verdict of every agent. Used on the dashboard and on the history page.
export default function ResearchTable({ items }) {
  const { download, busy, error } = useReportDownload()

  return (
    <>
      <Alert>{error}</Alert>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm" aria-label="Research runs">
          <thead className="text-slate-500">
            <tr>{HEADINGS.map((h) => <th key={h} className="py-1.5 pr-4 font-medium">{h}</th>)}</tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((task) => (
              <tr key={task.task_id} className="align-top">
                <td className="min-w-40 py-2.5 pr-4">
                  <Link to={`/research/${task.task_id}`} className="font-medium text-indigo-700 hover:underline">{task.ticker}</Link>
                  <span className="ml-2 text-xs text-slate-500">{task.market} · {task.requested_period}</span>
                  {task.company_name && <span className="block text-xs text-slate-500">{task.company_name}</span>}
                </td>
                <td className="py-2.5 pr-4">
                  <span className={`whitespace-nowrap rounded px-2 py-0.5 text-xs font-medium ${TASK_STATUS[task.status].style}`}>
                    {TASK_STATUS[task.status].text}
                  </span>
                </td>
                <td className="py-2.5 pr-4"><Verdict value={task.fundamental} /></td>
                <td className="py-2.5 pr-4"><Verdict value={task.technical} /></td>
                <td className="py-2.5 pr-4"><Verdict value={task.news} /></td>
                <td className="py-2.5 pr-4 whitespace-nowrap">
                  <Verdict value={task.risk_level} extra={task.risk_score != null && ` (${task.risk_score})`} />
                </td>
                <td className="py-2.5 pr-4 whitespace-nowrap text-slate-600">{formatDateTime(task.created_at)}</td>
                <td className="py-2.5 whitespace-nowrap">
                  {task.has_report ? ['pdf', 'md'].map((format) => (
                    <button key={format} type="button" disabled={busy !== ''} onClick={() => download(task.task_id, format)}
                      aria-label={`Download the ${task.ticker} report as ${format === 'pdf' ? 'PDF' : 'Markdown'}`}
                      className="mr-1 rounded border border-slate-300 px-2 py-0.5 text-xs text-slate-700 hover:bg-slate-50 disabled:opacity-50">
                      {busy === `${task.task_id}/${format}` ? '…' : format.toUpperCase()}
                    </button>
                  )) : <span className="text-slate-400">–</span>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}
