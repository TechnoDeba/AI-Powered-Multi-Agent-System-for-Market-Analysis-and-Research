import { useEffect, useState } from 'react'

import { api } from '../api/client'
import { useAuth } from '../auth/AuthContext'
import { useApiErrorHandler } from '../auth/useApiErrorHandler'
import { isActive } from './useResearchTask'

const REFRESH_MS = 3000

// One page of the research history. While a run on it is unfinished, the page reloads itself.
export function useResearchHistory({ limit = 20, offset = 0, ticker = '', status = '', withReport = false } = {}) {
  const { token } = useAuth()
  const handleError = useApiErrorHandler()
  const [state, setState] = useState({ page: null, error: '' })

  useEffect(() => {
    let cancelled = false
    let timer
    async function load() {
      try {
        const page = await api.getResearchHistory(token, { limit, offset, ticker, status, withReport })
        if (cancelled) return
        setState({ page, error: '' })
        if (page.items.some(isActive)) timer = setTimeout(load, REFRESH_MS)
      } catch (err) {
        if (!cancelled) setState((old) => ({ ...old, error: handleError(err) }))
      }
    }
    load()
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [token, handleError, limit, offset, ticker, status, withReport])

  return state
}
