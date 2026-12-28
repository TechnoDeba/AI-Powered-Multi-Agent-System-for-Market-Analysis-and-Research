// Small things that make the application pleasant to use: keyboard, addresses, progress, errors.
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

import { inShort } from '../agents'
import App from '../App'
import { AuthProvider } from '../auth/AuthProvider'
import ErrorBoundary from '../components/ErrorBoundary'
import { installFakeBackend, storeValidSession } from './fakeBackend'

vi.mock('../components/charts/Plot', () => ({ default: ({ label }) => <div role="img" aria-label={label} /> }))

function renderAt(path, { signedIn = true } = {}) {
  if (signedIn) storeValidSession()
  return render(<MemoryRouter initialEntries={[path]}><AuthProvider><App /></AuthProvider></MemoryRouter>)
}

describe('Search with the keyboard', () => {
  it('moves through the results with the arrow keys and closes with Escape', async () => {
    installFakeBackend()
    const user = userEvent.setup()
    renderAt('/')
    const box = await screen.findByLabelText('Search stocks')
    await user.type(box, 'reliance')
    const buttons = within(await screen.findByRole('list', { name: 'Search results' })).getAllByRole('button')

    await user.keyboard('{ArrowDown}{ArrowDown}{ArrowDown}')
    expect(buttons[1]).toHaveFocus() // stays on the last one
    await user.keyboard('{ArrowUp}{ArrowUp}')
    expect(box).toHaveFocus()
    await user.keyboard('{Escape}')
    expect(screen.queryByRole('list', { name: 'Search results' })).not.toBeInTheDocument()
  })

  it('opens the first result with Enter, but never one of an older search', async () => {
    installFakeBackend()
    const user = userEvent.setup()
    renderAt('/')
    const box = await screen.findByLabelText('Search stocks')
    await user.type(box, 'reliance')
    await screen.findByRole('list', { name: 'Search results' })
    await user.type(box, ' xyz{Enter}') // the list still shows the results for "reliance"
    expect(screen.getByRole('heading', { name: /Which company/ })).toBeInTheDocument()

    await user.clear(box)
    await user.type(box, 'apple')
    await screen.findByText('Apple Inc.')
    await user.keyboard('{Enter}')
    expect(await screen.findByRole('heading', { name: 'Apple Inc.' })).toBeInTheDocument()
  })
})

describe('A first visit', () => {
  it('asks one question and starts with a single click', async () => {
    const { state } = installFakeBackend()
    const user = userEvent.setup()
    renderAt('/')
    expect(await screen.findByRole('heading', { level: 1 })).toHaveTextContent('Which company do you want to understand?')
    expect(screen.getByRole('list', { name: 'Questions every report answers' })).toHaveTextContent('Is the business healthy?')
    expect(screen.queryByLabelText('Research figures')).not.toBeInTheDocument() // five zeros help nobody
    await user.click(screen.getByRole('button', { name: 'Infosys' }))
    expect(state.requests).toContainEqual({ kind: 'research', ticker: 'INFY', market: 'NSE' })
    expect(await screen.findByRole('heading', { name: 'Research on Infosys Limited' })).toBeInTheDocument()
  })

  it('says what to do when the field is empty', async () => {
    const { state } = installFakeBackend()
    const user = userEvent.setup()
    renderAt('/')
    await user.click(await screen.findByRole('button', { name: 'Get the report' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Type the name of a company first')
    expect(state.requests.some((r) => r.kind === 'research')).toBe(false)
  })
})

it('puts the verdicts into one sentence', () => {
  expect(inShort({ fundamental: 'strong', technical: 'mixed', news: 'neutral', risk_level: 'low' }))
    .toBe('The business looks healthy, the price has no clear direction, recent news is balanced and the risk is low.')
  expect(inShort({ fundamental: null, technical: 'insufficient_data', news: null, risk_level: 'high' })).toBe('The risk is high.')
  expect(inShort({})).toBe('')
})

describe('A finished run', () => {
  it('shows every verdict and opens the analysis behind it', async () => {
    const { state } = installFakeBackend()
    state.hasReport = true
    const user = userEvent.setup()
    renderAt('/research/7')
    const cards = await screen.findByRole('list', { name: 'Agent verdicts' })
    expect(cards).toHaveTextContent(/Yes, strong.*Down.*Balanced.*Moderate risk.*43\/100/)
    await user.click(within(cards).getByRole('button', { name: /How risky/ }))
    expect(screen.getByRole('tab', { name: 'Risk' })).toHaveAttribute('aria-selected', 'true')
  })

  it('does not offer an analysis that failed', async () => {
    const { state } = installFakeBackend()
    state.stages = ['partial']
    renderAt('/research/7')
    const cards = await screen.findByRole('list', { name: 'Agent verdicts' })
    expect(within(cards).getByRole('button', { name: /business healthy.*Not available/ })).toBeDisabled()
  })

  it('opens the tab named in the address, and the arrow keys change it', async () => {
    const { state } = installFakeBackend()
    state.hasReport = true
    const user = userEvent.setup()
    renderAt('/research/7?tab=progress')
    const progress = await screen.findByRole('tab', { name: 'How it ran' })
    expect(progress).toHaveAttribute('aria-selected', 'true')
    progress.focus()
    await user.keyboard('{ArrowRight}')
    expect(screen.getByRole('tab', { name: 'Report' })).toHaveFocus()
    expect(await screen.findByRole('navigation', { name: 'Report contents' })).toHaveTextContent('Technical analysis')
    expect(screen.getByRole('link', { name: 'Technical analysis' })).toHaveAttribute('href', '#section-technical')
    expect(document.title).toBe('Research on INFY · Stock Research Analyst')
  })
})

it('shows how far a running task is', async () => {
  const { state } = installFakeBackend()
  state.stages = ['running', 'completed']
  renderAt('/research/7')
  expect(await screen.findByRole('progressbar', { name: 'Research progress' })).toHaveAttribute('aria-valuenow', '1')
  await waitFor(() => expect(screen.queryByRole('progressbar')).not.toBeInTheDocument(), { timeout: 4000 })
})

it('can show the password while typing', async () => {
  installFakeBackend()
  const user = userEvent.setup()
  renderAt('/login', { signedIn: false })
  await user.click(await screen.findByRole('button', { name: 'Show password' }))
  expect(screen.getByLabelText('Password')).toHaveAttribute('type', 'text')
})

it('explains a page that breaks and recovers on the next one', () => {
  vi.spyOn(console, 'error').mockImplementation(() => {})
  const Broken = () => { throw new Error('boom') }
  const { rerender } = render(<ErrorBoundary resetKey="/a"><Broken /></ErrorBoundary>)
  expect(screen.getByRole('alert')).toHaveTextContent('This page could not be shown')
  rerender(<ErrorBoundary resetKey="/b"><p>Fine again</p></ErrorBoundary>)
  expect(screen.getByText('Fine again')).toBeInTheDocument()
})
