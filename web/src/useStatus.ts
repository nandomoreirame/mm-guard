import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError, getStatus, sendCommand } from './api'
import type { Status } from './status'

const POLL_MS = 1500

export interface Panel {
  status: Status | null
  error: ApiError | null
  busy: boolean
  notice: string
  run: (tokens: string[]) => Promise<void>
  reload: () => Promise<void>
}

// Polls the status one request at a time (the service can take seconds to answer) and runs commands.
export function useStatus(): Panel {
  const [status, setStatus] = useState<Status | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  const wake = useRef<() => void>(() => {})
  const alive = useRef(true)

  useEffect(() => {
    alive.current = true
    let timer: ReturnType<typeof setTimeout> | undefined
    const tick = async () => {
      try {
        const next = await getStatus()
        if (alive.current) {
          setStatus(next)
          setError(null)
        }
      } catch (caught) {
        if (alive.current) setError(caught instanceof ApiError ? caught : new ApiError(0, 'network'))
      }
      if (alive.current) timer = setTimeout(tick, POLL_MS)
    }
    wake.current = () => {
      clearTimeout(timer)
      void tick()
    }
    void tick()
    return () => {
      alive.current = false
      clearTimeout(timer)
    }
  }, [])

  const run = useCallback(async (tokens: string[]) => {
    setBusy(true)
    try {
      setNotice(await sendCommand(tokens))
      setError(null)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : new ApiError(0, 'network'))
    } finally {
      setBusy(false)
      wake.current()
    }
  }, [])

  // Reload reads the game again and never writes: the status comes back with a fresh search.
  const reload = useCallback(async () => {
    setBusy(true)
    try {
      setStatus(await getStatus(true))
      setError(null)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught : new ApiError(0, 'network'))
    } finally {
      setBusy(false)
    }
  }, [])

  return { status, error, busy, notice, run, reload }
}
