import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

window.scrollTo = () => {} // not part of jsdom

afterEach(() => {
  cleanup()
  localStorage.clear()
  vi.restoreAllMocks()
})
