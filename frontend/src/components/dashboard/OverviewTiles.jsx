import { Link } from 'react-router-dom'

import { api } from '../../api/client'
import { useAuth } from '../../auth/AuthContext'
import { useApiData } from '../../hooks/useApiData'

// `version` changes when a run starts or finishes, which reloads the figures.
export default function OverviewTiles({ version }) {
  const { token } = useAuth()
  const { data } = useApiData(version === null ? null : `overview/${version}`, () => api.getResearchOverview(token))

  const tiles = [
    { label: 'Research runs', value: data?.total, to: '/history' },
    { label: 'Running now', value: data?.active },
    { label: 'Reports ready', value: data?.reports, to: '/history?report=1' },
    { label: 'Stocks researched', value: data?.stocks },
    { label: 'With gaps or failed', value: data && data.partial + data.failed },
  ]
  return (
    <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5" aria-label="Research figures">
      {tiles.map(({ label, value, to }) => (
        <div key={label} className="rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-sm">
          <dt className="text-xs text-slate-500">
            {to ? <Link to={to} className="hover:text-indigo-700 hover:underline">{label}</Link> : label}
          </dt>
          <dd className="mt-1 text-2xl font-semibold tabular-nums">{value ?? '–'}</dd>
        </div>
      ))}
    </dl>
  )
}
