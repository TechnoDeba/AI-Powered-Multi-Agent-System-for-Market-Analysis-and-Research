import { Calculator, ChartLine, Database, Newspaper, PenLine, Scale, ShieldAlert, Workflow } from 'lucide-react'

// Who is who: one table for the agent map, the report's "by ..." badges and the landing page's "Meet the agents".
// The names and role names mirror backend/app/agents/catalog.py (backend/tests/test_report_agent.py checks they match).
// `see` is where "See it in action" goes in the app (real pages with live data; nothing here is a sample output).
export const AGENTS = {
  supervisor: { name: 'Supervisor', role: 'The manager', icon: Workflow, see: '/research/latest#agent-map', does: 'Reads your request, plans the steps, sends each to the right agent, checks results and retries failures.' },
  market_data: { name: 'Market data agent', role: 'The data collector', icon: Database, see: '/stock/NASDAQ/AAPL', does: 'Prices, company profile and statements from Yahoo Finance, with data checks and recorded sources.' },
  fundamental_analysis: { name: 'Fundamental analysis agent', role: 'The accountant', icon: Calculator, see: '/stock/NASDAQ/AAPL?tab=fundamental', does: 'Revenue, profit, debt and stability ratios, peers, and a financial-stability model.' },
  technical_analysis: { name: 'Technical analysis agent', role: 'The chart reader', icon: ChartLine, see: '/stock/NASDAQ/AAPL?tab=technical', does: 'SMA, EMA, RSI, MACD, volatility and a trend model.' },
  news_analysis: { name: 'News & sentiment agent', role: 'The journalist', icon: Newspaper, see: '/stock/NASDAQ/AAPL?tab=news', does: 'Recent news and press releases, sentiment, events and conflicting reports.' },
  risk_analysis: { name: 'Risk analysis agent', role: 'The risk officer', icon: ShieldAlert, see: '/stock/NASDAQ/AAPL?tab=risk', does: 'Volatility, drawdown, financial and sector risks, and where the other agents disagree.' },
  comparison_agent: { name: 'Comparison agent', role: 'The referee', icon: Scale, see: '/compare?tickers=AAPL,MSFT&market=NASDAQ&period=6M', does: 'Puts two or more companies side by side.' },
  report_agent: { name: 'Report generation agent', role: 'The writer', icon: PenLine, see: '/research#history', does: 'One cited report with PDF, Markdown and Excel downloads.' },
}

// the order of the landing page cards
export const AGENT_ORDER = ['supervisor', 'market_data', 'fundamental_analysis', 'technical_analysis', 'news_analysis', 'risk_analysis', 'comparison_agent', 'report_agent']

// 'market_data:INFY' (one company of a comparison) is the market data agent
export const agentKey = (agent) => (agent?.startsWith('market_data') ? 'market_data' : agent)
export const agentInfo = (agent) => AGENTS[agentKey(agent)] || { name: agent, role: '', icon: Workflow }

// Only internal paths may be used as a redirect target after signing in (no other sites, no protocol-relative URLs)
export function safeNext(value) {
  if (typeof value !== 'string' || !value.startsWith('/') || value.startsWith('//') || value.startsWith('/\\')) return null
  if ([...value].some((c) => c.charCodeAt(0) < 32)) return null // no control characters
  return value
}
