/** The company chat: rooms, messages and work given in a room (sprint 19). */

import { api, withQuery } from './client.js'

/**
 * @typedef {object} Room
 * @property {string} id
 * @property {'company' | 'department' | 'job'} kind
 * @property {string} title
 * @property {number} unread
 * @property {boolean} owner_reads
 */

/**
 * @typedef {object} ChatMessage
 * @property {string} id
 * @property {number} seq
 * @property {'text' | 'work' | 'card'} kind
 * @property {string} text
 * @property {string | null} by_name
 * @property {boolean} by_ai
 * @property {boolean} mine
 * @property {string | null} thread_id
 * @property {string | null} task_id
 * @property {string | null} approval_id
 * @property {string | null} status where the work of a thread stands
 * @property {string} at
 */

/**
 * @typedef {object} ChatPerson
 * @property {string} id
 * @property {string} name
 * @property {string} title
 * @property {boolean} ai
 * @property {{ type: string, title: string }[]} requests
 * @property {boolean} may_give
 */

const base = (companyId) => `/companies/${encodeURIComponent(companyId)}/chat`

/**
 * @param {string} companyId
 * @returns {Promise<{ rooms: Room[] }>}
 */
export function listRooms(companyId) {
  return api.get(`${base(companyId)}/rooms`)
}

/**
 * @param {string} companyId
 * @param {string} roomId
 * @param {number} [after] only messages after this position
 * @returns {Promise<{ room: Room, messages: ChatMessage[], people: ChatPerson[] }>}
 */
export function getMessages(companyId, roomId, after = 0) {
  return api.get(withQuery(`${base(companyId)}/rooms/${encodeURIComponent(roomId)}/messages`, { after }))
}

/**
 * @param {string} companyId
 * @param {string} roomId
 * @param {string} text
 * @returns {Promise<ChatMessage>}
 */
export function sendMessage(companyId, roomId, text) {
  return api.post(`${base(companyId)}/rooms/${encodeURIComponent(roomId)}/messages`, { text })
}

/**
 * @param {string} companyId
 * @param {string} roomId
 * @param {number} seq
 */
export function markRead(companyId, roomId, seq) {
  return api.post(`${base(companyId)}/rooms/${encodeURIComponent(roomId)}/read`, { seq })
}

/**
 * @param {string} companyId
 * @param {string} roomId
 * @param {{ member_id: string, type?: string, title?: string, note?: string }} body
 * @returns {Promise<ChatMessage>}
 */
export function giveWork(companyId, roomId, body) {
  return api.post(`${base(companyId)}/rooms/${encodeURIComponent(roomId)}/work`, body)
}
