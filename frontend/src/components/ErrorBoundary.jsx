import { Component } from 'react'

import { Button } from './ui'

// Catches errors while a page is drawn. Without it, one broken chart would leave a white screen.
// Opening another page (a new resetKey) tries again.
export default class ErrorBoundary extends Component {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  componentDidUpdate(previous) {
    if (this.state.failed && previous.resetKey !== this.props.resetKey) this.setState({ failed: false })
  }

  render() {
    if (!this.state.failed) return this.props.children
    return (
      <main className="mx-auto max-w-md px-4 py-24 text-center" role="alert">
        <h1 className="text-xl font-semibold">This page could not be shown</h1>
        <p className="mt-2 text-sm text-slate-600">Something went wrong while drawing it. Your saved research is not affected.</p>
        <div className="mt-6 flex justify-center gap-2">
          <Button onClick={() => window.location.reload()}>Reload the page</Button>
          <Button variant="secondary" onClick={() => window.location.assign('/')}>Go to the dashboard</Button>
        </div>
      </main>
    )
  }
}
