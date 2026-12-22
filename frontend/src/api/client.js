/**
 * The only module that calls `fetch` (plan/conventions.md).
 *
 * - Every request goes to the same origin under /api/v1, with the session cookie.
 * - Writes echo the XSRF-TOKEN cookie in the X-XSRF-Token header (CSRF protection).
 * - Error bodies `{"error": {"code", "message", "fields"}}` become an `ApiError`
 *   whose message can be shown to the owner as is.
 */

export const API_BASE = '/api/v1'
export const CSRF_COOKIE = 'XSRF-TOKEN'
export const CSRF_HEADER = 'X-XSRF-Token'

const SAFE_METHODS = new Set(['GET', 'HEAD', 'OPTIONS'])

/** @typedef {{ field: string, message: string }} FieldError */

/** @type {(() => void) | null} */
let onUnauthenticated = null

/**
 * Register what happens when the API answers 401 (nobody is logged in, or the
 * session ended). The app uses it to send the owner back to the login page.
 * @param {(() => void) | null} handler
 */
export function setUnauthenticatedHandler(handler) {
  onUnauthenticated = handler
}

export class ApiError extends Error {
  /**
   * @param {number} status HTTP status; 0 when the server could not be reached
   * @param {string} code machine-readable code, for example "company_not_found"
   * @param {string} message plain-language message for the owner
   * @param {FieldError[]} [fields] which inputs were not valid
   */
  constructor(status, code, message, fields = []) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.fields = fields
  }
}

/**
 * @param {string} name
 * @returns {string | null}
 */
export function readCookie(name) {
  const prefix = `${name}=`
  for (const part of document.cookie.split(';')) {
    const cookie = part.trim()
    if (cookie.startsWith(prefix)) {
      return decodeURIComponent(cookie.slice(prefix.length))
    }
  }
  return null
}

/**
 * @param {Response} response
 * @returns {Promise<any>}
 */
async function readJson(response) {
  const text = await response.text()
  if (!text) return null
  try {
    return JSON.parse(text)
  } catch {
    return null
  }
}

/**
 * Send one request to the API.
 *
 * @param {string} method HTTP method
 * @param {string} path path under /api/v1, for example "/me"
 * @param {{ body?: unknown, signal?: AbortSignal }} [options]
 * @returns {Promise<any>} the parsed JSON body, or null when there is none
 * @throws {ApiError}
 */
export async function request(method, path, { body, signal } = {}) {
  const headers = { Accept: 'application/json' }
  const raw = typeof Blob !== 'undefined' && body instanceof Blob
  if (body !== undefined) {
    // A part of a big file goes as it is; everything else is JSON
    headers['Content-Type'] = raw ? 'application/octet-stream' : 'application/json'
  }
  if (!SAFE_METHODS.has(method)) {
    const token = readCookie(CSRF_COOKIE)
    if (token) headers[CSRF_HEADER] = token
  }

  let response
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : raw ? body : JSON.stringify(body),
      credentials: 'same-origin',
      signal,
    })
  } catch (error) {
    if (error?.name === 'AbortError') throw error
    throw new ApiError(
      0,
      'network_error',
      'BusinessOS cannot be reached. Check your connection and try again.',
    )
  }

  const data = await readJson(response)
  if (!response.ok) {
    if (response.status === 401) onUnauthenticated?.()
    const error = data?.error
    throw new ApiError(
      response.status,
      error?.code ?? 'http_error',
      error?.message ?? `Something went wrong (error ${response.status}). Please try again.`,
      error?.fields ?? [],
    )
  }
  return data
}

/**
 * @param {string} path
 * @param {Record<string, string | null | undefined>} query empty values are left out
 * @returns {string}
 */
export function withQuery(path, query) {
  const given = Object.entries(query).filter(([, value]) => value)
  return given.length ? `${path}?${new URLSearchParams(given)}` : path
}

export const api = {
  /** @param {string} path @param {{ signal?: AbortSignal }} [options] */
  get: (path, options) => request('GET', path, options),
  /** @param {string} path @param {unknown} [body] @param {{ signal?: AbortSignal }} [options] */
  post: (path, body, options) => request('POST', path, { ...options, body }),
  /** @param {string} path @param {unknown} [body] @param {{ signal?: AbortSignal }} [options] */
  patch: (path, body, options) => request('PATCH', path, { ...options, body }),
  /** @param {string} path @param {unknown} [body] @param {{ signal?: AbortSignal }} [options] */
  put: (path, body, options) => request('PUT', path, { ...options, body }),
  /** @param {string} path @param {{ signal?: AbortSignal }} [options] */
  delete: (path, options) => request('DELETE', path, options),
}
