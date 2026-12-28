import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'

import { api } from '../api/client'
import { useAuth } from '../auth/AuthContext'
import { useApiErrorHandler } from '../auth/useApiErrorHandler'
import FundamentalPanel from '../components/analysis/FundamentalPanel'
import NewsPanel from '../components/analysis/NewsPanel'
import RiskPanel from '../components/analysis/RiskPanel'
import TechnicalPanel from '../components/analysis/TechnicalPanel'
import AgentIntro from '../components/AgentIntro'
import AppHeader from '../components/AppHeader'
import Loading from '../components/Loading'
import ReportView from '../components/report/ReportView'
import ProgressCard from '../components/research/ProgressCard'
import { TASK_STATUS } from '../components/research/status'
import VerdictCards from '../components/research/VerdictCards'
import Tabs from '../components/Tabs'
import { Alert, Button, Card } from '../components/ui'
import { usePageTitle } from '../hooks/usePageTitle'
import { isActive, useResearchTask } from '../hooks/useResearchTask'
import { useTabInAddress } from '../hooks/useTabInAddress'
import { formatDateTime } from '../utils/format'

const PANELS = {
  fundamental: { label: 'Fundamentals', Panel: FundamentalPanel },
  technical: { label: 'Technical', Panel: TechnicalPanel },
  news: { label: 'News', Panel: NewsPanel },
  risk: { label: 'Risk', Panel: RiskPanel },
}

// What can be shown for a finished run: the report, each analysis that was saved, and how it ran.
function tabsFor(task) {
  const saved = Object.keys(PANELS).filter((agent) => task.agents.some((run) => run.agent === agent && run.status !== 'failed'))
  return [
    ...(task.has_report ? [{ key: 'report', label: 'Report', icon: 'report' }] : []),
    ...saved.map((agent) => ({ key: agent, label: PANELS[agent].label, icon: agent })),
    { key: 'progress', label: 'How it ran', icon: 'progress' },
  ]
}

export default function ResearchPage() {
  const { taskId } = useParams()
  const { token } = useAuth()
  const handleError = useApiErrorHandler()
  const navigate = useNavigate()
  const { task, error } = useResearchTask(token, taskId)
  const [actionError, setActionError] = useState('')
  const [confirming, setConfirming] = useState(false)
  const [starting, setStarting] = useState(false)
  const [chosenTab, setChosenTab] = useTabInAddress()
  usePageTitle(task ? `Research on ${task.ticker}` : 'Research')

  async function runAgain() {
    setActionError('')
    setStarting(true)
    try {
      const started = await api.startResearch(token, {
        ticker: task.ticker, market: task.market, period: task.requested_period,
        agents: task.trace?.request.agents,
      })
      navigate(`/research/${started.task_id}`)
    } catch (err) {
      setActionError(handleError(err))
    } finally {
      setStarting(false)
    }
  }

  async function remove() {
    try {
      await api.deleteResearch(token, task.task_id)
      navigate('/')
    } catch (err) {
      setActionError(handleError(err))
    }
  }

  const status = task && TASK_STATUS[task.status]
  const conflicts = task?.trace?.conflicts ?? []
  const tabs = task && !isActive(task) ? tabsFor(task) : []
  // The report comes first. Without one, the progress explains why.
  const tab = tabs.find((t) => t.key === chosenTab)?.key ?? (task?.has_report ? 'report' : 'progress')
  const Panel = PANELS[tab]?.Panel

  return (
    <div className="min-h-screen">
      <AppHeader />
      <main className="mx-auto max-w-5xl space-y-6 px-4 py-6">
        <Link to="/" className="text-sm text-brand-600 hover:underline">← Dashboard</Link>
        <Alert>{error || actionError}</Alert>
        {!task && !error && <Loading>Loading research…</Loading>}

        {task && (
          <>
            <section className="flex flex-wrap items-end justify-between gap-4">
              <div>
                <h1 className="text-3xl font-semibold tracking-tight">Research on {task.company_name ?? task.trace?.request.company_name ?? task.ticker}</h1>
                <p className="mt-1 flex flex-wrap items-center gap-2 text-sm text-slate-500">
                  <span role="status" className={`rounded px-2 py-0.5 text-xs font-medium ${status.style}`}>{status.text}</span>
                  {task.ticker} · {task.market} · {task.requested_period} · requested {formatDateTime(task.created_at)}
                  {task.completed_at && task.trace && ` · took ${task.trace.total_seconds.toFixed(1)} s`}
                </p>
              </div>
              {!isActive(task) && (
                <div className="flex gap-2">
                  <Button variant="secondary" onClick={runAgain} disabled={starting}>{starting ? 'Starting…' : 'Run again'}</Button>
                  {confirming ? (
                    <>
                      <Button variant="danger" onClick={remove}>Delete for good</Button>
                      <Button variant="secondary" onClick={() => setConfirming(false)}>Keep</Button>
                    </>
                  ) : (
                    <Button variant="danger" onClick={() => setConfirming(true)}>Delete</Button>
                  )}
                </div>
              )}
            </section>

            {task.trace?.request.notes.length > 0 && (
              <p className="text-sm text-slate-600">{task.trace.request.notes.join(' ')}</p>
            )}

            {!isActive(task) && task.verdicts && (
              <VerdictCards verdicts={task.verdicts} agents={task.trace?.request.agents ?? Object.keys(PANELS)}
                openable={tabs.map((t) => t.key)} onOpen={setChosenTab} />
            )}

            {tabs.length > 0 && <Tabs label="Research results" tabs={tabs} active={tab} onChange={setChosenTab} />}

            {tab === 'report' && <ReportView taskId={task.task_id} />}
            {tab === 'progress' && <ProgressCard task={task} />}
            {Panel && (
              <>
                <AgentIntro agent={tab} />
                <p className="text-sm text-slate-500">Saved with this run on {formatDateTime(task.completed_at)}. The numbers do not change afterwards.</p>
                <Panel market={task.market} ticker={task.ticker} period={task.requested_period} taskId={task.task_id} />
              </>
            )}
            {tab === 'progress' && !task.has_report && !isActive(task) && (
              <p className="text-sm text-slate-600">
                {task.status === 'failed' ? 'There is no report, because no analysis succeeded. ' : 'This run has no report. '}
                Use "Run again" to try once more.
              </p>
            )}

            {/* The report has its own section for conflicts. */}
            {conflicts.length > 0 && !isActive(task) && !task.has_report && (
              <Card title="Conflicting findings" description="Where the analyses disagree. This is shown, not hidden.">
                <ul className="list-disc space-y-1 pl-5 text-sm text-amber-900" aria-label="Conflicting findings">
                  {conflicts.map((text) => <li key={text}>{text}</li>)}
                </ul>
              </Card>
            )}

            <p className="text-sm">
              <Link to={`/stocks/${task.market}/${encodeURIComponent(task.ticker)}`} className="text-brand-600 hover:underline">
                Open {task.ticker} with live data and charts →
              </Link>
            </p>
          </>
        )}
      </main>
    </div>
  )
}
