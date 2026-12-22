/** The client's review of a cut: the owner's door and the public door (a token), one shape. */

import { api } from '@/api/client.js'

/**
 * @typedef {object} ReviewNote
 * @property {string} id
 * @property {number} section
 * @property {number | null} at_second
 * @property {string} kind
 * @property {string} text
 * @property {string | null} heading_new
 * @property {'client' | 'owner'} by
 * @property {'page' | 'pasted'} source
 */

/**
 * @typedef {object} ReviewSection
 * @property {number} number
 * @property {string} title
 * @property {number | null} start
 * @property {number | null} end
 * @property {boolean} good
 * @property {ReviewNote[]} notes
 */

/**
 * @typedef {object} Review
 * @property {string} id
 * @property {number} round
 * @property {'open' | 'sent' | 'answered' | 'approved'} state
 * @property {ReviewSection[]} sections
 * @property {string | null} video_url
 * @property {number[]} waiting sections that have neither "Looks good" nor a change
 * @property {string} language
 */

/**
 * @typedef {object} ChangeRow
 * @property {string} note_id
 * @property {number} section
 * @property {string} section_title
 * @property {number | null} at_second
 * @property {string} kind
 * @property {string} text
 * @property {string} by
 * @property {string} source
 * @property {'must_cut' | 'must_keep' | 'words' | 'heading' | 'free'} rule
 * @property {string[]} phrases
 * @property {string | null} heading_new
 * @property {string | null} [caption]
 * @property {boolean} for_a_person
 */

/**
 * @typedef {object} ReviewPanel
 * @property {Review | null} review
 * @property {ChangeRow[]} changes
 * @property {boolean} link_is_on
 * @property {boolean} may_write_ok
 * @property {boolean} ok_written
 */

/**
 * What the client page needs from a door. `get` and the acts return the review (public) or the
 * panel (owner); `review` pulls the review out of either.
 * @typedef {object} Door
 * @property {() => Promise<any>} get
 * @property {(note: object) => Promise<any>} note
 * @property {(section: number) => Promise<any>} good
 * @property {() => Promise<any>} send
 * @property {() => Promise<any>} approveAll
 * @property {(answer: any) => Review | null} review
 */

const ownerBase = (companyId, orderId) =>
  `/companies/${encodeURIComponent(companyId)}/video/orders/${encodeURIComponent(orderId)}/review`

/** @returns {Door} */
export const ownerDoor = (companyId, orderId) => {
  const base = ownerBase(companyId, orderId)
  return {
    get: () => api.get(base),
    note: (note) => api.post(`${base}/note`, note),
    good: (section) => api.post(`${base}/good`, { section }),
    send: () => api.post(`${base}/send`),
    approveAll: () => api.post(`${base}/approve-all`),
    review: (answer) => answer.review,
  }
}

/** @returns {Door} */
export const publicDoor = (token) => {
  const base = `/video-review/${encodeURIComponent(token)}`
  return {
    get: () => api.get(base),
    note: (note) => api.post(`${base}/note`, note),
    good: (section) => api.post(`${base}/good`, { section }),
    send: () => api.post(`${base}/send`),
    approveAll: () => api.post(`${base}/approve-all`),
    review: (answer) => answer,
  }
}

export const openReview = (companyId, orderId) => api.post(`${ownerBase(companyId, orderId)}/open`)
export const removeNote = (companyId, orderId, noteId) =>
  api.post(`${ownerBase(companyId, orderId)}/note/${encodeURIComponent(noteId)}/remove`)
export const correctWords = (companyId, orderId, noteId, text) =>
  api.post(`${ownerBase(companyId, orderId)}/words/${encodeURIComponent(noteId)}`, { text })
/** @param {{ free?: boolean, extra_minor?: number }} [how] */
export const giveRound = (companyId, orderId, how = {}) =>
  api.post(`${ownerBase(companyId, orderId)}/round`, how)
export const writeOk = (companyId, orderId) => api.post(`${ownerBase(companyId, orderId)}/ok`)
export const makeLink = (companyId, orderId) => api.post(`${ownerBase(companyId, orderId)}/link`)
export const pasteComments = (companyId, orderId, text) =>
  api.post(`${ownerBase(companyId, orderId)}/paste`, { text })
export const getPanel = (companyId, orderId) => api.get(ownerBase(companyId, orderId))
