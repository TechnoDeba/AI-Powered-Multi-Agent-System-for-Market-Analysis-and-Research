import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

import App from '../App'
import { AuthProvider } from '../auth/AuthProvider'
import { historyItem, installFakeBackend, storeValidSession } from './fakeBackend'

vi.mock('../components/charts/Plot', () => ({ default: ({ label }) => <div role="img" aria-label={label} /> }))

function renderAt(path) {
  storeValidSession()
  return render(<MemoryRouter initialEntries={[path]}><AuthProvider><App /></AuthProvider></MemoryRouter>)
}

const rows = () => within(screen.getByRole('table', { name: 'Research runs' })).getAllByRole('row').slice(1)

describe('Dashboard', () => {
  it('shows the figures and what every agent concluded', async () => {
    const { state } = installFakeBackend()
    state.research = [
      historyItem(3, 'INFY'),
      historyItem(2, 'INFY', { status: 'partial', fundamental: null }),
      historyItem(1, 'TCS', { status: 'failed', has_report: false, fundamental: null, technical: null, news: null, risk_level: null, risk_score: null }),
    ]
    renderAt('/')
    await waitFor(() => expect(screen.getByLabelText('Research figures')).toHaveTextContent('Research runs3'))
    const figures = screen.getByLabelText('Research figures')
    expect(figures).toHaveTextContent('Running now0')
    expect(figures).toHaveTextContent('Reports ready2')
    expect(figures).toHaveTextContent('Stocks researched2')
    expect(figures).toHaveTextContent('With gaps or failed2')

    const latest = within(screen.getByRole('list', { name: 'Latest reports' })).getAllByRole('listitem')
    expect(latest[0]).toHaveTextContent(/INFY Limited.*Yes, strong.*Down.*Balanced.*Moderate risk/)
    expect(latest[1]).toHaveTextContent('Completed with gaps')
    expect(latest[2]).toHaveTextContent('Failed')
  })

  it('updates by itself when a run finishes', async () => {
    const { state } = installFakeBackend()
    state.research = [historyItem(7, 'INFY', { status: 'running', has_report: false })]
    state.afterHistory = () => { state.research = [historyItem(7, 'INFY')] }
    renderAt('/')
    expect(await screen.findByText('Running')).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByText('Running')).not.toBeInTheDocument(), { timeout: 5000 })
    await waitFor(() => expect(screen.getByLabelText('Research figures')).toHaveTextContent('Running now0'))
  }, 10000)

  it('starts research from the watchlist', async () => {
    const { state } = installFakeBackend()
    state.watchlist = [{ saved_stock_id: 1, ticker: 'INFY', market: 'NSE', created_at: '2026-01-01T00:00:00Z' }]
    const user = userEvent.setup()
    renderAt('/')
    await user.click(await screen.findByRole('button', { name: 'Research INFY (NSE)' }))
    expect(state.requests).toContainEqual({ kind: 'research', ticker: 'INFY', market: 'NSE' })
    expect(await screen.findByRole('heading', { name: 'Research on Infosys Limited' })).toBeInTheDocument()
  })
})

describe('Research history page', () => {
  it('compares the runs in a table', async () => {
    const { state } = installFakeBackend()
    state.research = [historyItem(2, 'INFY'), historyItem(1, 'TCS', { status: 'failed', has_report: false })]
    renderAt('/history')
    await waitFor(() => expect(rows()).toHaveLength(2))
    expect(rows()[0]).toHaveTextContent(/INFY Limited.*Completed.*strong.*downward.*neutral.*moderate \(43\)/)
    expect(within(rows()[1]).queryByRole('button')).not.toBeInTheDocument() // a failed run has nothing to export
  })

  it('filters by ticker, status and report', async () => {
    const { state } = installFakeBackend()
    state.research = [historyItem(3, 'INFY'), historyItem(2, 'TCS'), historyItem(1, 'TCS', { status: 'failed', has_report: false })]
    const user = userEvent.setup()
    renderAt('/')
    await user.click(await screen.findByRole('link', { name: 'History' }))
    await waitFor(() => expect(rows()).toHaveLength(3))

    await user.type(screen.getByLabelText('Filter by ticker'), 'tcs')
    await waitFor(() => expect(rows()).toHaveLength(2))
    await user.click(screen.getByLabelText('Only with a report'))
    await waitFor(() => expect(rows()).toHaveLength(1))
    await user.selectOptions(screen.getByLabelText('Filter by status'), 'failed')
    expect(await screen.findByText('No run matches these filters.')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Clear filters' }))
    await waitFor(() => expect(rows()).toHaveLength(3))
  })

  it('pages through a long history', async () => {
    const { state } = installFakeBackend()
    state.research = Array.from({ length: 23 }, (_, i) => historyItem(23 - i, `T${23 - i}`))
    const user = userEvent.setup()
    renderAt('/history')
    expect(await screen.findByText('Page 1 of 2 (23 runs)')).toBeInTheDocument()
    expect(rows()).toHaveLength(20)
    await user.click(screen.getByRole('button', { name: 'Older' }))
    await waitFor(() => expect(rows()).toHaveLength(3))
    expect(screen.getByRole('button', { name: 'Older' })).toBeDisabled()
  })

  it('exports a report from the list', async () => {
    const { state } = installFakeBackend()
    state.research = [historyItem(7, 'INFY')]
    const saved = []
    vi.stubGlobal('URL', Object.assign(URL, { createObjectURL: () => 'blob:x', revokeObjectURL: () => {} }))
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function click() { saved.push(this.download) })
    const user = userEvent.setup()
    renderAt('/history')
    await user.click(await screen.findByRole('button', { name: 'Download the INFY report as PDF' }))
    await waitFor(() => expect(saved).toEqual(['INFY_NSE_2026-12-23_research.pdf']))
  })
})

describe('Saved analyses of a run', () => {
  it('opens each analysis from the run, not with new data', async () => {
    const { state } = installFakeBackend()
    state.hasReport = true
    const user = userEvent.setup()
    renderAt('/research/7')
    expect(await screen.findByRole('tab', { name: 'Report' })).toHaveAttribute('aria-selected', 'true')

    for (const [tab, heading] of [['Fundamentals', 'Fundamental analysis'], ['Technical', 'Technical analysis'], ['News', 'News and sentiment'], ['Risk', 'Risk analysis']]) {
      await user.click(screen.getByRole('tab', { name: tab }))
      expect(await screen.findByRole('heading', { name: heading })).toBeInTheDocument()
    }
    expect(state.requests).toEqual(['fundamental', 'technical', 'news', 'risk'].map((agent) => ({ kind: 'saved', agent })))
    await user.click(screen.getByRole('tab', { name: 'How it ran' }))
    expect(screen.getByRole('list', { name: 'Agent progress' })).toBeInTheDocument()
  })

  it('has no tab for an analysis that failed', async () => {
    const { state } = installFakeBackend()
    state.stages = ['partial']
    renderAt('/research/7')
    expect(await screen.findByRole('tab', { name: 'Technical' })).toBeInTheDocument()
    expect(screen.queryByRole('tab', { name: 'Fundamentals' })).not.toBeInTheDocument()
  })
})
