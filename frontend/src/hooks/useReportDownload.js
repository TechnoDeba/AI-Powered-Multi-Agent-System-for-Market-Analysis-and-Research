import { useState } from 'react'

import { api } from '../api/client'
import { useAuth } from '../auth/AuthContext'
import { useApiErrorHandler } from '../auth/useApiErrorHandler'

// Fetches a report file with the user's token and hands it to the browser as a download.
// `busy` names the running download, e.g. "7/pdf".
export function useReportDownload() {
  const { token } = useAuth()
  const handleError = useApiErrorHandler()
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')

  async function download(taskId, format) {
    setError('')
    setBusy(`${taskId}/${format}`)
    try {
      const { blob, filename } = await api.downloadReport(token, taskId, format)
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = filename ?? `research-report.${format}`
      link.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (err) {
      setError(handleError(err))
    } finally {
      setBusy('')
    }
  }

  return { download, busy, error }
}
