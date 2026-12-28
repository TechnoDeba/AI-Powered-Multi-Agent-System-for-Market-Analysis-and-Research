import { useSearchParams } from 'react-router-dom'

// Keeps the open tab in the address (?tab=risk), so a refresh or a shared link opens the same one.
export function useTabInAddress() {
  const [params, setParams] = useSearchParams()
  function choose(key) {
    setParams((old) => {
      const next = new URLSearchParams(old)
      next.set('tab', key)
      return next
    }, { replace: true })
  }
  return [params.get('tab'), choose]
}
