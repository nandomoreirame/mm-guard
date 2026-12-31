import type { Status } from './status'

export class ApiError extends Error {
  constructor(
    public status: number,
    public reason: string,
  ) {
    super(`${status} ${reason}`)
  }
}

const TIMEOUT_MS = 20000
// The service searches the game again on a reload, which can take minutes.
const RELOAD_TIMEOUT_MS = 160000

async function call(path: string, init?: RequestInit, timeoutMs = TIMEOUT_MS): Promise<unknown> {
  const control = new AbortController()
  const timer = setTimeout(() => control.abort(), timeoutMs)
  let response: Response
  try {
    response = await fetch(path, { ...init, signal: control.signal })
  } catch (error) {
    const timedOut = error instanceof DOMException && error.name === 'AbortError'
    throw new ApiError(0, timedOut ? 'timeout' : 'network')
  } finally {
    clearTimeout(timer)
  }
  let body: { ok?: boolean; error?: string } & Record<string, unknown> = {}
  try {
    body = await response.json()
  } catch {
    // an empty or broken answer is handled below
  }
  if (!response.ok) throw new ApiError(response.status, body.error ?? 'error')
  return body
}

// fresh=true is the Reload button: the service looks for its objects again (read-only).
export async function getStatus(fresh = false): Promise<Status> {
  return (await (fresh
    ? call('/api/status?fresh=1', undefined, RELOAD_TIMEOUT_MS)
    : call('/api/status'))) as Status
}

export async function sendCommand(tokens: string[]): Promise<string> {
  const body = (await call('/api/command', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ tokens }),
  })) as { result?: string }
  return body.result ?? ''
}
