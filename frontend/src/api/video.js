/** The doubts of a video order: the questions, the message to the client, the answers. */

import { api } from '@/api/client.js'

/**
 * @typedef {object} Doubt
 * @property {string} id
 * @property {string} key
 * @property {'code' | 'editor'} source
 * @property {string} question
 * @property {{ key: string, label: string }[]} choices
 * @property {string} default
 * @property {'found' | 'asked' | 'answered'} state
 * @property {string | null} answer
 * @property {string | null} proposed
 * @property {boolean} defaulted
 * @property {string} words
 */

/**
 * @typedef {object} DoubtMessage
 * @property {string} id
 * @property {string} text
 * @property {string | null} sent_on
 * @property {string | null} answer_text
 */

/** @typedef {{ doubts: Doubt[], ask: DoubtMessage | null, note: DoubtMessage | null, answer_within_hours: number }} DoubtsPanel */

const base = (companyId, orderId) =>
  `/companies/${encodeURIComponent(companyId)}/video/orders/${encodeURIComponent(orderId)}/doubts`

/** @returns {Promise<DoubtsPanel>} */
export const getDoubts = (companyId, orderId) => api.get(base(companyId, orderId))

/** @returns {Promise<DoubtsPanel>} */
export const doubtsSent = (companyId, orderId) => api.post(`${base(companyId, orderId)}/sent`)

/** @returns {Promise<DoubtsPanel>} */
export const pasteDoubtsAnswer = (companyId, orderId, text) =>
  api.post(`${base(companyId, orderId)}/answer`, { text })

/**
 * @param {Record<string, string>} [chosen] the owner's own choice for a doubt: {doubt id: key}
 * @returns {Promise<DoubtsPanel>}
 */
export const useDoubtAnswers = (companyId, orderId, chosen = {}) =>
  api.post(`${base(companyId, orderId)}/use`, { chosen })

/** @returns {Promise<DoubtsPanel>} */
export const doubtsNoteSent = (companyId, orderId) =>
  api.post(`${base(companyId, orderId)}/note-sent`)
