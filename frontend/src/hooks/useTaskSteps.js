import { useCallback, useEffect, useState } from 'react'
import { Research } from '../api'

// The Supervisor's plan and the live status of each step (GET /api/research/{id}/steps), polled every 1.5 s while the task runs.
// One loop per research page: the agent map, the timeline and the page's routing chips all read this.
export default function useTaskSteps(taskId, running) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [tick, setTick] = useState(0)

  useEffect(() => {
    if (!taskId) return undefined
    let stop = false
    const load = () =>
      Research.steps(taskId)
        .then((d) => {
          if (!stop) {
            setData(d)
            setError('')
          }
        })
        .catch((e) => !stop && setError(e.message))
    load()
    if (!running) return () => { stop = true }
    const t = setInterval(load, 1500)
    return () => {
      stop = true
      clearInterval(t)
    }
  }, [taskId, running, tick])

  const reload = useCallback(() => setTick((n) => n + 1), [])
  return { data, error, reload }
}
