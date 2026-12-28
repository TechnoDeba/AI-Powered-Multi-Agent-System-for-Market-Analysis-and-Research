import { Link } from 'react-router-dom'

import ResearchTable from './research/ResearchTable'
import { Alert, Card } from './ui'

// The latest runs on the dashboard. The page loads them, because the figures above need them too.
export default function ResearchHistoryCard({ page, error }) {
  return (
    <Card title="Recent research" description="Your latest runs and what each agent concluded.">
      <Alert>{error}</Alert>
      {!page && !error && <p className="text-sm text-slate-500">Loading…</p>}
      {page?.total === 0 && (
        <p className="text-sm text-slate-500">
          No research yet. Start one above, or press "Research" next to a stock in your watchlist.
        </p>
      )}
      {page?.total > 0 && (
        <>
          <ResearchTable items={page.items} />
          <p className="mt-3 text-sm">
            <Link to="/history" className="text-indigo-600 hover:underline">All {page.total} runs, with search and filters →</Link>
          </p>
        </>
      )}
    </Card>
  )
}
