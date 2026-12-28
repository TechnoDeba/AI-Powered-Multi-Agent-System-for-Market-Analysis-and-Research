import { useEffect, useRef } from 'react'
import { Navigate, Route, Routes, useLocation, useNavigationType } from 'react-router-dom'

import { GuestRoute, ProtectedRoute } from './auth/ProtectedRoute'
import ErrorBoundary from './components/ErrorBoundary'
import AuthPage from './pages/AuthPage'
import HistoryPage from './pages/HistoryPage'
import ResearchPage from './pages/ResearchPage'
import StockPage from './pages/StockPage'
import WorkspacePage from './pages/WorkspacePage'

export default function App() {
  const { pathname } = useLocation()
  const navigationType = useNavigationType()

  // A newly opened page starts at the top; the back button keeps the old position.
  // Changing only the tab or a filter in the address does not move the page.
  const shownPath = useRef(pathname)
  useEffect(() => {
    if (shownPath.current === pathname) return
    shownPath.current = pathname
    if (navigationType !== 'POP') window.scrollTo({ top: 0, behavior: 'instant' })
  }, [pathname, navigationType])

  return (
    <ErrorBoundary resetKey={pathname}>
      <Routes>
        <Route path="/" element={<ProtectedRoute><WorkspacePage /></ProtectedRoute>} />
        <Route path="/stocks/:market/:ticker" element={<ProtectedRoute><StockPage /></ProtectedRoute>} />
        <Route path="/history" element={<ProtectedRoute><HistoryPage /></ProtectedRoute>} />
        <Route path="/research/:taskId" element={<ProtectedRoute><ResearchPage /></ProtectedRoute>} />
        <Route path="/login" element={<GuestRoute><AuthPage mode="login" /></GuestRoute>} />
        <Route path="/register" element={<GuestRoute><AuthPage mode="register" /></GuestRoute>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </ErrorBoundary>
  )
}
