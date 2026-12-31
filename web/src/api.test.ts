import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, getStatus, sendCommand } from './api'

function reply(status: number, body: unknown) {
  return vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status }))
}

afterEach(() => vi.unstubAllGlobals())

describe('api', () => {
  it('reads the status', async () => {
    vi.stubGlobal('fetch', reply(200, { service: 'active' }))
    expect((await getStatus()).service).toBe('active')
  })

  it('asks for a fresh status when reloading', async () => {
    const fetchMock = reply(200, { service: 'active' })
    vi.stubGlobal('fetch', fetchMock)
    await getStatus()
    await getStatus(true)
    expect(fetchMock.mock.calls[0][0]).toBe('/api/status')
    expect(fetchMock.mock.calls[1][0]).toBe('/api/status?fresh=1')
  })

  it('posts a command as json and returns the service answer', async () => {
    const fetchMock = reply(200, { ok: true, result: 'water: 10 -> 1000' })
    vi.stubGlobal('fetch', fetchMock)
    expect(await sendCommand(['water'])).toBe('water: 10 -> 1000')
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/command')
    expect(init.method).toBe('POST')
    expect(init.headers['Content-Type']).toBe('application/json')
    expect(JSON.parse(init.body)).toEqual({ tokens: ['water'] })
  })

  it('turns an error answer into an ApiError with the server reason', async () => {
    vi.stubGlobal('fetch', reply(503, { ok: false, error: 'service-down' }))
    await expect(getStatus()).rejects.toMatchObject({ status: 503, reason: 'service-down' })
    vi.stubGlobal('fetch', reply(400, { ok: false, error: 'unknown command: rm' }))
    await expect(sendCommand(['rm'])).rejects.toBeInstanceOf(ApiError)
  })

  it('reports a network failure as status 0', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    await expect(getStatus()).rejects.toMatchObject({ status: 0, reason: 'network' })
  })
})
