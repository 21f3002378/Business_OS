import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { uploadFile } from '@/api/media.js'

const json = (body, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

describe('uploadFile', () => {
  const calls = []

  beforeEach(() => {
    calls.length = 0
    localStorage.clear()
  })
  afterEach(() => vi.unstubAllGlobals())

  /** A server that has some parts already. */
  function server({ received = [], fail = null } = {}) {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url, options) => {
        calls.push(`${options.method} ${url.replace('/api/v1/companies/c1/media', '')}`)
        if (url.endsWith('/uploads') && options.method === 'POST') {
          return json({ id: 'u1', part_bytes: 4, parts_needed: 3, parts_received: [] })
        }
        if (url.endsWith('/uploads/u1')) {
          return json({ id: 'u1', part_bytes: 4, parts_needed: 3, parts_received: received })
        }
        if (url.includes('/parts/')) {
          if (fail && url.endsWith(`/parts/${fail}`)) throw new TypeError('offline')
          return json({ parts_received: [] })
        }
        return json({ id: 'f1', name: 'a.mp4' })
      }),
    )
  }

  const file = () => new File(['0123456789'], 'a.mp4', { lastModified: 1 })
  const options = { ownerType: 'order', ownerId: 'o1' }

  it('sends the parts one by one and says how far it is', async () => {
    server()
    const seen = []
    await uploadFile('c1', file(), { ...options, onProgress: (fraction) => seen.push(fraction) })

    expect(calls.filter((call) => call.includes('/parts/'))).toEqual([
      'PUT /uploads/u1/parts/1',
      'PUT /uploads/u1/parts/2',
      'PUT /uploads/u1/parts/3',
    ])
    expect(seen).toEqual([1 / 3, 2 / 3, 1])
    expect(calls.at(-1)).toBe('POST /uploads/u1/finish')
  })

  it('goes on after a broken connection without sending the first parts again', async () => {
    server({ fail: 2 })
    await expect(uploadFile('c1', file(), options)).rejects.toThrow()

    calls.length = 0
    server({ received: [1] })
    await uploadFile('c1', file(), options)

    expect(calls.filter((call) => call.includes('/parts/'))).toEqual([
      'PUT /uploads/u1/parts/2',
      'PUT /uploads/u1/parts/3',
    ])
  })
})
