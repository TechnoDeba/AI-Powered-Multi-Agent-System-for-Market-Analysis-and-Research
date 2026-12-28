import { useEffect } from 'react'

const APP_NAME = 'Stock Research Analyst'

// The browser tab says which page is open; useful when several reports are open side by side.
export function usePageTitle(title) {
  useEffect(() => {
    document.title = title ? `${title} · ${APP_NAME}` : APP_NAME
  }, [title])
}
