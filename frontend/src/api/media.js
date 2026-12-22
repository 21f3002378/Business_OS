/** The media files of a thing (an order): upload in parts, list, change the role. */

import { ApiError, api, withQuery } from '@/api/client.js'

/**
 * @typedef {object} MediaFile
 * @property {string} id
 * @property {string} name
 * @property {string} role
 * @property {'video' | 'audio' | 'picture'} kind
 * @property {number} size
 * @property {number | null} duration
 * @property {string} state
 * @property {string} created_at
 * @property {string | null} shape
 * @property {string | null} [who] The person of a sound file, or the one a camera shows
 */

const base = (companyId) => `/companies/${encodeURIComponent(companyId)}/media`

/** @returns {Promise<{ files: MediaFile[], roles: string[] }>} */
export const listMedia = (companyId, ownerType, ownerId) =>
  api.get(withQuery(`${base(companyId)}/files`, { owner_type: ownerType, owner_id: ownerId }))

export const changeRole = (companyId, fileId, role, who) =>
  api.patch(`${base(companyId)}/files/${encodeURIComponent(fileId)}`, {
    role,
    ...(who === undefined ? {} : { who }),
  })

export const contentUrl = (companyId, fileId) =>
  `/api/v1${base(companyId)}/files/${encodeURIComponent(fileId)}/content`

const RESUME = 'businessos.uploads'

/** What an unfinished upload of this file was called, kept in the browser to resume it. */
const resumeKey = (ownerId, file) => `${ownerId}:${file.name}:${file.size}:${file.lastModified}`

function remembered() {
  try {
    return JSON.parse(localStorage.getItem(RESUME) ?? '{}')
  } catch {
    return {}
  }
}

function remember(key, uploadId) {
  const all = remembered()
  if (uploadId) all[key] = uploadId
  else delete all[key]
  localStorage.setItem(RESUME, JSON.stringify(all))
}

/**
 * Send one file in parts. After a broken connection, call it again with the same file: the parts
 * that arrived are not sent twice.
 * @param {string} companyId
 * @param {File} file
 * @param {{ ownerType: string, ownerId: string, role?: string,
 *   onProgress?: (fraction: number) => void, signal?: AbortSignal }} options
 * @returns {Promise<MediaFile>}
 */
export async function uploadFile(companyId, file, options) {
  const { ownerType, ownerId, role = 'unknown', onProgress, signal } = options
  const key = resumeKey(ownerId, file)
  let upload = null
  const known = remembered()[key]
  if (known) {
    try {
      upload = await api.get(`${base(companyId)}/uploads/${known}`, { signal })
    } catch (error) {
      if (!(error instanceof ApiError) || error.status !== 404) throw error
      remember(key, null)
    }
  }
  upload ??= await api.post(
    `${base(companyId)}/uploads`,
    { name: file.name, size: file.size, owner_type: ownerType, owner_id: ownerId, role },
    { signal },
  )
  remember(key, upload.id)

  const done = new Set(upload.parts_received)
  const step = upload.part_bytes
  for (let number = 1; number <= upload.parts_needed; number += 1) {
    if (!done.has(number)) {
      const part = file.slice((number - 1) * step, number * step)
      await api.put(`${base(companyId)}/uploads/${upload.id}/parts/${number}`, part, { signal })
      done.add(number)
    }
    onProgress?.(done.size / upload.parts_needed)
  }
  const saved = await api.post(`${base(companyId)}/uploads/${upload.id}/finish`, {}, { signal })
  remember(key, null)
  return saved
}

/**
 * @typedef {object} Machine
 * @property {string} name
 * @property {string} last_seen
 * @property {boolean} seen_lately
 * @property {{ ability: string, label: string }[]} can
 * @property {{ ability: string, label: string, fix: string }[]} cannot
 * @property {Record<string, any>} facts
 */

/** @returns {Promise<{ machines: Machine[], hint: string | null }>} */
export const getMachines = (companyId) => api.get(`${base(companyId)}/machines`)
