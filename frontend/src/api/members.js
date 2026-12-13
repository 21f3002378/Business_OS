/** One employee's job: what they do, may use and when they work. */

import { api } from './client.js'

/**
 * @typedef {object} Profile
 * @property {string} member_id
 * @property {boolean} can_work false while the employee has no job in the app yet
 * @property {string | null} mission
 * @property {string[]} responsibilities
 * @property {string[]} out_of_scope
 * @property {string[]} may_use
 * @property {{ key: string, title: string, button: string | null }[]} work
 * @property {{ label: string, next_run_at: string | null }[]} works_when
 */

/**
 * @param {string} companyId
 * @param {string} memberId
 * @returns {Promise<Profile>}
 */
export function getProfile(companyId, memberId) {
  return api.get(
    `/companies/${encodeURIComponent(companyId)}/members/${encodeURIComponent(memberId)}`,
  )
}
