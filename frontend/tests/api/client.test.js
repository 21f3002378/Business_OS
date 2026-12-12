import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { api, ApiError, readCookie, setUnauthenticatedHandler } from '@/api/client.js'

import { clearCookies, jsonResponse } from '../helpers.js'

let fetchMock

beforeEach(() => {
  fetchMock = vi.fn()
  vi.stubGlobal('fetch', fetchMock)
  clearCookies()
})

afterEach(() => {
  setUnauthenticatedHandler(null)
  clearCookies()
})

describe('request', () => {
  it('sends reads to /api/v1 with the session cookie and no CSRF header', async () => {
    document.cookie = 'XSRF-TOKEN=abc'
    fetchMock.mockResolvedValue(jsonResponse(200, { ok: true }))

    await expect(api.get('/me')).resolves.toEqual({ ok: true })

    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/v1/me')
    expect(init.method).toBe('GET')
    expect(init.credentials).toBe('same-origin')
    expect(init.headers.Accept).toBe('application/json')
    expect(init.headers['X-XSRF-Token']).toBeUndefined()
    expect(init.body).toBeUndefined()
  })

  it('echoes the XSRF-TOKEN cookie in the X-XSRF-Token header on writes', async () => {
    document.cookie = `XSRF-TOKEN=${encodeURIComponent('Ij.token/+=')}`
    fetchMock.mockResolvedValue(jsonResponse(201, { id: 'c1' }))

    await api.post('/companies', { name: 'Sitara' })

    const [, init] = fetchMock.mock.calls[0]
    expect(init.method).toBe('POST')
    expect(init.headers['X-XSRF-Token']).toBe('Ij.token/+=')
    expect(init.headers['Content-Type']).toBe('application/json')
    expect(JSON.parse(init.body)).toEqual({ name: 'Sitara' })
  })

  it('sends a write without the header when there is no CSRF cookie yet', async () => {
    fetchMock.mockResolvedValue(jsonResponse(200, { user: { id: 1 } }))

    await api.post('/auth/login', { email: 'a@example.com', password: 'x' })

    const [, init] = fetchMock.mock.calls[0]
    expect(init.headers['X-XSRF-Token']).toBeUndefined()
  })

  it('turns an error body into an ApiError with the server message and fields', async () => {
    fetchMock.mockResolvedValue(
      jsonResponse(422, {
        error: {
          code: 'validation_error',
          message: 'Some details are missing or not valid.',
          fields: [{ field: 'name', message: 'Enter a name.' }],
        },
      }),
    )

    const error = await api.post('/companies', {}).catch((e) => e)

    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({
      status: 422,
      code: 'validation_error',
      message: 'Some details are missing or not valid.',
      fields: [{ field: 'name', message: 'Enter a name.' }],
    })
  })

  it('gives a plain message when the error body is not in our format', async () => {
    fetchMock.mockResolvedValue(new Response('<html>Bad gateway</html>', { status: 502 }))

    const error = await api.get('/me').catch((e) => e)

    expect(error).toBeInstanceOf(ApiError)
    expect(error.status).toBe(502)
    expect(error.code).toBe('http_error')
    expect(error.message).toContain('error 502')
    expect(error.fields).toEqual([])
  })

  it('reports a failed connection as status 0', async () => {
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'))

    const error = await api.get('/me').catch((e) => e)

    expect(error).toBeInstanceOf(ApiError)
    expect(error.status).toBe(0)
    expect(error.code).toBe('network_error')
  })

  it('passes an aborted request through unchanged', async () => {
    const abort = new DOMException('The operation was aborted.', 'AbortError')
    fetchMock.mockRejectedValue(abort)

    await expect(api.get('/me')).rejects.toBe(abort)
  })

  it('returns null for an empty body', async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }))

    await expect(api.delete('/anything')).resolves.toBeNull()
  })

  it('tells the app when the session has ended (401)', async () => {
    const handler = vi.fn()
    setUnauthenticatedHandler(handler)
    fetchMock.mockResolvedValue(
      jsonResponse(401, {
        error: { code: 'unauthenticated', message: 'Please log in to continue.' },
      }),
    )

    await expect(api.get('/me')).rejects.toMatchObject({ status: 401, code: 'unauthenticated' })
    expect(handler).toHaveBeenCalledOnce()
  })

  it('does not call the handler for other errors', async () => {
    const handler = vi.fn()
    setUnauthenticatedHandler(handler)
    fetchMock.mockResolvedValue(
      jsonResponse(404, {
        error: { code: 'company_not_found', message: 'We could not find that company.' },
      }),
    )

    await expect(api.get('/companies/x')).rejects.toMatchObject({ status: 404 })
    expect(handler).not.toHaveBeenCalled()
  })
})

describe('readCookie', () => {
  it('finds a cookie among others and decodes it', () => {
    document.cookie = 'other=1'
    document.cookie = `XSRF-TOKEN=${encodeURIComponent('a b')}`

    expect(readCookie('XSRF-TOKEN')).toBe('a b')
  })

  it('returns null when the cookie is missing', () => {
    expect(readCookie('XSRF-TOKEN')).toBeNull()
  })
})
