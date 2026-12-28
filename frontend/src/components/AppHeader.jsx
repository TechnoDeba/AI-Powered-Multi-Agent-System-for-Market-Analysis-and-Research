import { Link, NavLink } from 'react-router-dom'

import { useAuth } from '../auth/AuthContext'
import StockSearch from './StockSearch'
import { Button } from './ui'

export default function AppHeader() {
  const { user, logout } = useAuth()

  return (
    <header className="top-0 z-30 lg:sticky border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-4 gap-y-3 px-4 py-3 lg:flex-nowrap">
        <Link to="/" className="flex shrink-0 items-center gap-2 font-semibold text-slate-900"><img src="/favicon.svg" alt="" className="h-7 w-7" />Stock Research Analyst</Link>
        <nav className="flex gap-1 text-sm" aria-label="Main">
          {[['/', 'Dashboard'], ['/history', 'History']].map(([to, label]) => (
            <NavLink key={to} to={to} end
              className={({ isActive }) => `rounded-md px-2.5 py-1 ${isActive ? 'bg-brand-50 font-medium text-brand-700' : 'text-slate-600 hover:bg-slate-100'}`}>
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="order-3 w-full lg:order-2 lg:w-auto lg:min-w-0 lg:flex-1">
          <StockSearch />
        </div>
        <div className="order-2 ml-auto flex shrink-0 items-center gap-3 text-sm lg:order-3">
          <span title={user.email} className="hidden max-w-44 truncate text-slate-600 sm:inline">{user.email}</span>
          <Button variant="secondary" onClick={logout}>Sign out</Button>
        </div>
      </div>
    </header>
  )
}
