import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { useAuth } from '../auth/AuthContext'
import { Alert, Button, Field, inputClass } from '../components/ui'
import { usePageTitle } from '../hooks/usePageTitle'

const MIN_PASSWORD_LENGTH = 8

// Mirrors the backend rules so users get instant feedback; the backend still checks everything.
function validateRegistration(password, confirmPassword) {
  if (password.length < MIN_PASSWORD_LENGTH) return `Password must be at least ${MIN_PASSWORD_LENGTH} characters`
  if (!/[A-Za-z]/.test(password) || !/\d/.test(password))
    return 'Password must contain at least one letter and one number'
  if (password !== confirmPassword) return 'Passwords do not match'
  return null
}

const POINTS = [
  ['Four agents, one question', 'Fundamentals, price trend, news and risk are studied separately, then compared.'],
  ['Every number has a source', 'Facts, calculations and judgements are labelled, with links to where they came from.'],
  ['Gaps are shown, not hidden', 'If data is missing or the agents disagree, the report says so.'],
]

function Introduction() {
  return (
    <section className="max-w-md">
      <p className="text-3xl font-semibold tracking-tight">Stock Research Analyst</p>
      <p className="mt-2 text-slate-600">Ask about a company on NSE, BSE, NYSE or Nasdaq and get a report you can check.</p>
      <ul className="mt-8 hidden space-y-5 lg:block">
        {POINTS.map(([title, text]) => (
          <li key={title} className="border-l-2 border-indigo-500 pl-4">
            <p className="font-medium">{title}</p>
            <p className="text-sm text-slate-600">{text}</p>
          </li>
        ))}
      </ul>
    </section>
  )
}

// One component for both screens: mode is "login" or "register".
export default function AuthPage({ mode }) {
  const isRegister = mode === 'register'
  const { login, register } = useAuth()
  const navigate = useNavigate()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [visible, setVisible] = useState(false)
  const [error, setError] = useState('')
  usePageTitle(isRegister ? 'Create account' : 'Sign in')
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    if (isRegister) {
      const problem = validateRegistration(password, confirmPassword)
      if (problem) return setError(problem)
    }
    setSubmitting(true)
    try {
      await (isRegister ? register(email, password) : login(email, password))
      navigate('/', { replace: true })
    } catch (err) {
      setError(err.message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-5xl flex-col items-center justify-center gap-10 px-4 py-10 lg:flex-row lg:gap-20">
      <Introduction />
      <div className="w-full max-w-sm animate-appear rounded-xl border border-slate-200 bg-white p-8 shadow-sm">
        <h1 className="text-xl font-semibold">{isRegister ? 'Create your account' : 'Sign in'}</h1>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4" noValidate>
          <Field label="Email" id="email">
            <input id="email" type="email" autoComplete="email" required className={inputClass}
              value={email} onChange={(e) => setEmail(e.target.value)} />
          </Field>
          <Field label="Password" id="password">
            <div className="relative">
              <input id="password" type={visible ? 'text' : 'password'} required className={`${inputClass} pr-16`}
                autoComplete={isRegister ? 'new-password' : 'current-password'}
                value={password} onChange={(e) => setPassword(e.target.value)} />
              <button type="button" onClick={() => setVisible(!visible)} aria-label={visible ? 'Hide password' : 'Show password'}
                className="absolute inset-y-0 right-0 px-3 text-xs font-medium text-indigo-600 hover:text-indigo-800">
                {visible ? 'Hide' : 'Show'}
              </button>
            </div>
          </Field>
          {isRegister && (
            <Field label="Confirm password" id="confirm-password">
              <input id="confirm-password" type={visible ? 'text' : 'password'} autoComplete="new-password" required
                className={inputClass} value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)} />
            </Field>
          )}
          {isRegister && (
            <p className="text-xs text-slate-500">
              At least {MIN_PASSWORD_LENGTH} characters, with at least one letter and one number.
            </p>
          )}

          <Alert>{error}</Alert>

          <Button type="submit" className="w-full" disabled={submitting || !email || !password}>
            {submitting ? 'Please wait…' : isRegister ? 'Create account' : 'Sign in'}
          </Button>
        </form>

        <p className="mt-6 text-center text-sm text-slate-600">
          {isRegister ? 'Already have an account? ' : 'New here? '}
          <Link to={isRegister ? '/login' : '/register'} className="font-medium text-indigo-600 hover:underline">
            {isRegister ? 'Sign in' : 'Create an account'}
          </Link>
        </p>
      </div>
    </main>
  )
}
