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
 * @property {string} currency
 * @property {Trust[]} trust empty for who changes nothing in the records
 * @property {Performance} performance
 */

/**
 * How much one employee may do alone in one kind of work.
 * @typedef {object} Trust
 * @property {string} tool_key
 * @property {string} label
 * @property {boolean} costs_money more freedom needs an amount
 * @property {'ask' | 'report' | 'allow' | 'refuse'} level
 * @property {number | null} limit_amount_minor above it the employee asks
 * @property {number | null} general_limit_minor of the rule for everybody; the lower one counts
 * @property {'report' | 'allow' | null} next_level
 * @property {string | null} why_not why there is no next step now
 * @property {{ approved: number, changed: number, rejected: number, done_alone: number,
 *   marked_wrong: number }} record
 */

/**
 * Null where there is too little to say something.
 * @typedef {object} Performance
 * @property {number} done
 * @property {number | null} answered
 * @property {number | null} approved_at_once
 * @property {number | null} marked
 * @property {number | null} marked_right
 * @property {number} cost_micros this month, in millionths of a US dollar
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

/**
 * More freedom for one kind of work, one step at a time, or less. The same twice changes nothing.
 * @param {string} companyId
 * @param {string} memberId
 * @param {{ tool_key: string, level: 'ask' | 'report' | 'allow',
 *   limit_amount_minor: number | null }} change
 * @returns {Promise<Profile>}
 */
export function changeTrust(companyId, memberId, change) {
  return api.post(`${path(companyId, memberId)}/trust`, change)
}

/**
 * @typedef {object} JobCard
 * @property {string} mission
 * @property {string[]} duties
 * @property {string[]} locked_limits set by the app, cannot be taken away
 * @property {string[]} own_limits
 * @property {string[]} may_use
 * @property {boolean} changed_by_owner
 * @property {boolean} can_undo
 * @property {string[]} warnings
 */

/**
 * @param {string} companyId
 * @param {string} memberId
 * @returns {Promise<JobCard>}
 */
export const getJobCard = (companyId, memberId) => api.get(`${path(companyId, memberId)}/job-card`)

/**
 * @param {string} companyId
 * @param {string} memberId
 * @param {{ mission: string, duties: string[], own_limits: string[] }} card
 * @returns {Promise<JobCard>}
 */
export const saveJobCard = (companyId, memberId, card) =>
  api.put(`${path(companyId, memberId)}/job-card`, card)

/**
 * @param {string} companyId
 * @param {string} memberId
 * @returns {Promise<JobCard>}
 */
export const undoJobCard = (companyId, memberId) =>
  api.post(`${path(companyId, memberId)}/job-card/undo`, {})

/**
 * @param {string} companyId
 * @param {string} memberId
 * @returns {Promise<JobCard>}
 */
export const defaultJobCard = (companyId, memberId) =>
  api.post(`${path(companyId, memberId)}/job-card/default`, {})

/**
 * @typedef {object} LevelChoice
 * @property {'light' | 'normal' | 'strong' | null} level
 * @property {{ level: 'light' | 'normal' | 'strong', label: string, credits: number }[]} options
 *   empty: this AI service has no choice
 */

/**
 * @param {string} companyId
 * @param {string} memberId
 * @returns {Promise<LevelChoice>}
 */
export const getModelLevel = (companyId, memberId) =>
  api.get(`${path(companyId, memberId)}/model-level`)

/**
 * @param {string} companyId
 * @param {string} memberId
 * @param {'light' | 'normal' | 'strong' | null} level
 * @returns {Promise<LevelChoice>}
 */
export const setModelLevel = (companyId, memberId, level) =>
  api.put(`${path(companyId, memberId)}/model-level`, { level })

/**
 * One employee's desk: the header, what it was given and reported, and what it passed on.
 * @param {string} companyId
 * @param {string} memberId
 */
export const getDesk = (companyId, memberId) => api.get(`${path(companyId, memberId)}/desk`)
