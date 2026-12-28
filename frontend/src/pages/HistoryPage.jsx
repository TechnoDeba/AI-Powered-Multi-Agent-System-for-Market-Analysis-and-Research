import { useSearchParams } from 'react-router-dom'

import AppHeader from '../components/AppHeader'
import Loading from '../components/Loading'
import ResearchTable from '../components/research/ResearchTable'
import { TASK_STATUS } from '../components/research/status'
import { Alert, Button, Card, fieldBaseClass } from '../components/ui'
import { usePageTitle } from '../hooks/usePageTitle'
import { useResearchHistory } from '../hooks/useResearchHistory'

const PAGE_SIZE = 20

// The filters live in the address, so a filtered list can be bookmarked and the back button works.
export default function HistoryPage() {
  usePageTitle('Research history')
  const [params, setParams] = useSearchParams()
  const ticker = params.get('q') ?? ''
  const status = params.get('status') ?? ''
  const withReport = params.get('report') === '1'
  const pageNumber = Math.max(1, Number.parseInt(params.get('page'), 10) || 1)
  const { page, error } = useResearchHistory({
    limit: PAGE_SIZE, offset: (pageNumber - 1) * PAGE_SIZE, ticker: ticker.trim(), status, withReport,
  })
  const lastPage = page ? Math.max(1, Math.ceil(page.total / PAGE_SIZE)) : 1
  const filtered = Boolean(ticker || status || withReport)

  function change(name, value, replace = false) {
    setParams((old) => {
      const next = new URLSearchParams(old)
      if (value) next.set(name, value)
      else next.delete(name)
      if (name !== 'page') next.delete('page') // a new filter starts at the first page
      return next
    }, { replace })
  }

  return (
    <div className="min-h-screen">
      <AppHeader />
      <main className="mx-auto max-w-6xl px-4 py-8">
        <Card title="Research history" description="Every run is kept with its results and its report, exactly as they were on that day.">
          <div className="mb-4 flex flex-wrap items-center gap-3 text-sm">
            <input aria-label="Filter by ticker" placeholder="Ticker, e.g. INFY" maxLength={20} className={`${fieldBaseClass} uppercase`}
              value={ticker} onChange={(e) => change('q', e.target.value, true)} />
            <select aria-label="Filter by status" className={fieldBaseClass} value={status} onChange={(e) => change('status', e.target.value)}>
              <option value="">Every status</option>
              {Object.entries(TASK_STATUS).map(([value, { text }]) => <option key={value} value={value}>{text}</option>)}
            </select>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={withReport} onChange={(e) => change('report', e.target.checked ? '1' : '')} />
              Only with a report
            </label>
            {filtered && <Button variant="secondary" onClick={() => setParams({})}>Clear filters</Button>}
          </div>

          <Alert>{error}</Alert>
          {!page && !error && <Loading lines={8} />}
          {page?.items.length === 0 && (
            <p className="text-sm text-slate-500">{filtered ? 'No run matches these filters.' : 'No research yet.'}</p>
          )}
          {page?.items.length > 0 && <ResearchTable items={page.items} />}

          {page && lastPage > 1 && (
            <nav className="mt-4 flex items-center gap-3 text-sm" aria-label="Pages">
              <Button variant="secondary" disabled={pageNumber <= 1} onClick={() => change('page', String(pageNumber - 1))}>Newer</Button>
              <span>Page {pageNumber} of {lastPage} ({page.total} runs)</span>
              <Button variant="secondary" disabled={pageNumber >= lastPage} onClick={() => change('page', String(pageNumber + 1))}>Older</Button>
            </nav>
          )}
        </Card>
      </main>
    </div>
  )
}
