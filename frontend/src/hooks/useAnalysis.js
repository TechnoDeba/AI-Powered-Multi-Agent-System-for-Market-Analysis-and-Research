import { api } from '../api/client'
import { useAuth } from '../auth/AuthContext'
import { useApiData } from './useApiData'

const RUN_AGENT = {
  fundamental: (token, s) => api.getFundamentalAnalysis(token, s.market, s.ticker),
  technical: (token, s) => api.getTechnicalAnalysis(token, s.market, s.ticker, s.period),
  news: (token, s) => api.getNewsAnalysis(token, s.market, s.ticker),
  risk: (token, s) => api.getRiskAnalysis(token, s.market, s.ticker, s.period),
}

// The result of one agent. With a taskId it is the output saved in that research run,
// otherwise the agent runs now with today's data.
export function useAnalysis(agent, { market, ticker, period, taskId }) {
  const { token } = useAuth()
  const key = taskId ? `saved/${taskId}/${agent}` : `${agent}/${market}/${ticker}/${period ?? ''}`
  return useApiData(key, () =>
    taskId ? api.getSavedAnalysis(token, taskId, agent) : RUN_AGENT[agent](token, { market, ticker, period }),
  )
}
