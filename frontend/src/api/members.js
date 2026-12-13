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
 * @property {{ key: string, title: string }[]} work
 * @property {string} contact_id whom the owner asks: this employee, or one above
 * @property {{ key: string, button: string, done_by_id: string }[]} requests what the owner can
 *   ask this employee for; empty for who is not a contact
 * @property {{ label: string, next_run_at: string | null }[]} works_when
 * @property {string} status
 * @property {Supervision | null} supervision null for staff
 */

/** @typedef {'end_probation' | 'pause' | 'go_on' | 'let_go'} MemberStep */

/**
 * How an employee is doing, from the records.
 * @typedef {object} Evidence
 * @property {number} done
 * @property {number} approved
 * @property {number} changed
 * @property {number} rejected
 * @property {number} waiting
 * @property {number} corrected tasks where the app corrected the AI's answer
 * @property {number} marked_right
 * @property {number} marked_wrong
 */

/**
 * @typedef {object} Supervision
 * @property {Evidence} evidence
 * @property {MemberStep[]} steps what the owner can decide now
 * @property {string | null} started_on null for employees that came with the company
 * @property {string | null} ended_on when the probation ended
 */

/**
 * @param {string} companyId
 * @param {string} memberId
 */
const path = (companyId, memberId) =>
  `/companies/${encodeURIComponent(companyId)}/members/${encodeURIComponent(memberId)}`

/**
 * @param {string} companyId
 * @param {string} memberId
 * @returns {Promise<Profile>}
 */
export function getProfile(companyId, memberId) {
  return api.get(path(companyId, memberId))
}

/**
 * End the probation, pause, go on or let go. The same step twice changes nothing.
 * @param {string} companyId
 * @param {string} memberId
 * @param {MemberStep} step
 * @returns {Promise<Profile>}
 */
export function takeStep(companyId, memberId, step) {
  return api.post(`${path(companyId, memberId)}/step`, { step })
}
