/** Who asked whom and what they answered, put together by the server from the saved work. */

import { api } from './client.js'

/**
 * @typedef {object} Line
 * @property {string} key
 * @property {'started' | 'asked' | 'answered' | 'waits' | 'asked_owner' | 'owner' | 'closed'
 *   | 'done' | 'stopped'} kind
 * @property {string} at
 * @property {string | null} from_id null for the owner and for the clock
 * @property {string | null} to_id
 * @property {string | null} text null when `hidden`
 * @property {boolean} hidden only the owner may read it
 * @property {string} task_id
 */

/**
 * @typedef {object} Conversation
 * @property {string} task_id
 * @property {string} title
 * @property {string} status
 * @property {string} started_at
 * @property {string[]} member_ids
 * @property {Line[]} [lines] of one conversation
 * @property {Line} [last_line] in a list
 */

/** @param {string} companyId */
const base = (companyId) => `/companies/${encodeURIComponent(companyId)}`

/**
 * @param {string} companyId
 * @param {string} taskId any part of the work
 * @returns {Promise<Conversation>}
 */
export function getConversation(companyId, taskId) {
  return api.get(`${base(companyId)}/tasks/${encodeURIComponent(taskId)}/conversation`)
}

/**
 * Newest first: all of them, or those of one employee or one room.
 * @param {string} companyId
 * @param {{ departmentId?: string, memberId?: string, cursor?: string | null }} [query]
 * @returns {Promise<{ items: Conversation[], nextCursor: string | null }>}
 */
export async function listConversations(companyId, { departmentId, memberId, cursor } = {}) {
  const query = new URLSearchParams()
  if (departmentId) query.set('department_id', departmentId)
  if (memberId) query.set('member_id', memberId)
  if (cursor) query.set('cursor', cursor)
  const answer = await api.get(`${base(companyId)}/conversations?${query}`)
  return { items: answer.conversations, nextCursor: answer.next_cursor }
}
