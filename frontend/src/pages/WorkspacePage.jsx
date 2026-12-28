import AppHeader from '../components/AppHeader'
import OverviewTiles from '../components/dashboard/OverviewTiles'
import PreferencesCard from '../components/PreferencesCard'
import NewResearchCard from '../components/research/NewResearchCard'
import ResearchHistoryCard from '../components/ResearchHistoryCard'
import WatchlistCard from '../components/WatchlistCard'
import { usePageTitle } from '../hooks/usePageTitle'
import { useResearchHistory } from '../hooks/useResearchHistory'

export default function WorkspacePage() {
  usePageTitle('Dashboard')
  const { page, error } = useResearchHistory({ limit: 5 })
  const version = page && page.items.map((task) => `${task.task_id}${task.status}`).join()

  return (
    <div className="min-h-screen">
      <AppHeader />

      <main className="mx-auto max-w-6xl space-y-6 px-4 py-8">
        <NewResearchCard />
        <ResearchHistoryCard page={page} error={error} />
        {page?.total > 0 && <OverviewTiles version={version} />}
        <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
          <WatchlistCard />
          <PreferencesCard />
        </div>
      </main>
    </div>
  )
}
