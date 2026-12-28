import { useState } from 'react'
import { useNavigate } from 'react-router-dom'

import { AGENT_KEYS, AGENTS } from '../../agents'
import { api } from '../../api/client'
import { useAuth } from '../../auth/AuthContext'
import { useApiErrorHandler } from '../../auth/useApiErrorHandler'
import Icon from '../icons'
import { Alert } from '../ui'

const POPULAR = [
  { name: 'Apple', ticker: 'AAPL', market: 'NASDAQ' },
  { name: 'Infosys', ticker: 'INFY', market: 'NSE' },
  { name: 'Reliance', ticker: 'RELIANCE', market: 'NSE' },
  { name: 'Microsoft', ticker: 'MSFT', market: 'NASDAQ' },
  { name: 'HDFC Bank', ticker: 'HDFCBANK', market: 'NSE' },
]

// The first thing on the dashboard: name a company, or press one, and the research starts.
export default function NewResearchCard() {
  const { token } = useAuth()
  const handleError = useApiErrorHandler()
  const navigate = useNavigate()
  const [query, setQuery] = useState('')
  const [error, setError] = useState('')
  const [studying, setStudying] = useState('') // the company or request being started

  async function start(name, request) {
    setError('')
    setStudying(name)
    try {
      const task = await api.startResearch(token, request)
      navigate(`/research/${task.task_id}`)
    } catch (err) {
      setError(handleError(err))
      setStudying('')
    }
  }

  function submit(event) {
    event.preventDefault()
    const text = query.trim()
    if (text.length < 2) return setError('Type the name of a company first, for example Infosys.')
    start(text, { query: text })
  }

  return (
    <section className="rounded-xl bg-brand-900 px-5 py-8 text-white sm:px-10 sm:py-10">
      <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">Which company do you want to understand?</h1>
      <p className="mt-2 text-brand-100">Type its name. In a few seconds you get a clear report on these four questions.</p>

      <form onSubmit={submit} className="mt-6 flex flex-col gap-2 sm:flex-row">
        <input aria-label="Company to research" placeholder="Infosys, or Apple over 2 years" maxLength={200} disabled={studying !== ''}
          className="min-w-0 flex-1 rounded-lg bg-white px-4 py-3 text-slate-900 placeholder:text-slate-500 focus:outline-none focus:ring-4 focus:ring-amber-300"
          value={query} onChange={(e) => setQuery(e.target.value)} />
        <button type="submit" disabled={studying !== ''}
          className="rounded-lg bg-amber-400 px-6 py-3 font-semibold text-slate-900 transition hover:bg-amber-300 disabled:opacity-70">
          {studying ? 'Working…' : 'Get the report'}
        </button>
      </form>

      <div className="mt-3 flex flex-wrap items-center gap-2 text-sm">
        <span className="text-brand-100">Or try one:</span>
        {POPULAR.map(({ name, ...stock }) => (
          <button key={name} type="button" disabled={studying !== ''} onClick={() => start(name, stock)}
            className="rounded-full border border-brand-300 px-3 py-1 transition hover:bg-white hover:text-brand-900 disabled:opacity-50">{name}</button>
        ))}
      </div>
      {error && <div className="mt-4"><Alert>{error}</Alert></div>}

      <p aria-live="polite" className="mt-8 border-t border-brand-700 pt-6 text-sm text-brand-100">
        {studying ? `Finding answers about ${studying}…` : 'Every report answers'}
      </p>
      <ul className="mt-3 grid gap-x-6 gap-y-3 sm:grid-cols-2 lg:grid-cols-4" aria-label="Questions every report answers">
        {AGENT_KEYS.map((agent) => (
          <li key={agent} className={`flex items-center gap-3 font-medium ${studying ? 'animate-pulse' : ''}`}>
            <Icon name={agent} className="h-6 w-6 text-amber-300" />{AGENTS[agent].question}
          </li>
        ))}
      </ul>
    </section>
  )
}
