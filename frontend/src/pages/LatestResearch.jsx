import { useEffect, useState } from 'react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { Network } from 'lucide-react'
import { Research } from '../api'
import { Alert, Card, Spinner } from '../components/ui'

// /research/latest[#agent-map]: opens your most recent research (the landing page's "See it in action" for the Supervisor).
// With no research yet it says so and offers to start one; nothing is shown that you did not run.
export default function LatestResearch() {
  const { hash } = useLocation()
  const [state, setState] = useState({ loading: true })

  useEffect(() => {
    let stop = false
    Research.history({ limit: 1, sort: 'newest' })
      .then((d) => !stop && setState({ id: d.items?.[0]?.task_id ?? null }))
      .catch((e) => !stop && setState({ error: e.message }))
    return () => { stop = true }
  }, [])

  if (state.loading) return <Spinner className="mt-16" />
  if (state.error) return <Alert>{state.error}</Alert>
  if (state.id) return <Navigate to={`/research/${state.id}${hash || ''}`} replace />
  return (
    <Card title="Agent map" icon={Network}>
      <p className="text-sm text-beige-300">You have not run any research yet. Start one and the agent map shows each agent at work, node by node.</p>
      <Link to="/research" className="glass glass-orange mt-4 inline-flex rounded-lg px-3 py-1.5 text-sm font-medium">Start a research</Link>
    </Card>
  )
}
