/** Requests that wait for the owner's decision. */

import { api, withQuery } from './client.js'

/**
 * @typedef {'pending' | 'approved' | 'rejected' | 'changed' | 'outdated' | 'expired'
 *   | 'withdrawn' | 'by_rule'} ApprovalStatus
 */

/**
 * What the owner sees is exactly what happens: a request is never edited.
 * @typedef {object} Approval
 * @property {string} id
 * @property {string} task_id
 * @property {string} requested_by_id
 * @property {number} round 1, and one more for every new request after a change
 * @property {ApprovalStatus} status
 * @property {string} summary
 * @property {number | null} amount_minor
 * @property {Record<string, any>} card orders, money, warnings, limits, who found what
 * @property {string} created_at
 * @property {string} expires_at
 * @property {string | null} decided_at
 * @property {string | null} reason the owner's words, or why it was closed
 * @property {{ headline: string } & Record<string, any> | null} outcome
 */

/** @param {string} companyId */
const base = (companyId) => `/companies/${encodeURIComponent(companyId)}/approvals`

/**
 * The requests that wait, newest first.
 * @param {string} companyId
 * @returns {Promise<Approval[]>}
 */
export async function listWaitingApprovals(companyId) {
  return (await api.get(withQuery(base(companyId), { status: 'pending' }))).approvals
}

/**
 * The same decision twice changes nothing the second time.
 * @param {string} companyId
 * @param {string} approvalId
 * @param {'approve' | 'reject' | 'change'} decision
 * @param {string} [reason] needed for a change
 * @returns {Promise<Approval>}
 */
export function decide(companyId, approvalId, decision, reason) {
  return api.post(`${base(companyId)}/${encodeURIComponent(approvalId)}/decide`, {
    decision,
    reason: reason || null,
  })
}

/**
 * What was done without asking and the owner has not seen yet, newest first.
 * @param {string} companyId
 * @returns {Promise<Approval[]>}
 */
export async function listTold(companyId) {
  return (await api.get(`${base(companyId)}/told`)).approvals
}

/**
 * @param {string} companyId
 * @param {string[]} approvalIds what was on the screen
 * @returns {Promise<Approval[]>} what is left to read
 */
export async function markSeen(companyId, approvalIds) {
  return (await api.post(`${base(companyId)}/told/seen`, { approval_ids: approvalIds })).approvals
}
