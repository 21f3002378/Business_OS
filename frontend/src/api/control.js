/** The owner's control: what was decided, and the rules for what employees may do. */

import { api, withQuery } from './client.js'

/** @typedef {'ask' | 'report' | 'allow' | 'refuse'} RuleName */

/**
 * @typedef {object} Rule
 * @property {string} id
 * @property {string} tool_key
 * @property {RuleName} rule
 * @property {'all' | 'role' | 'member'} applies_to
 * @property {string} target a role key or a member id; empty for everyone
 * @property {number | null} limit_amount_minor above it the owner is asked
 * @property {Record<string, string>} limit_quantities
 */

/**
 * @typedef {object} Action something employees may change
 * @property {string} tool_key
 * @property {string} label
 * @property {boolean} costs_money
 */

/** @param {string} companyId */
const base = (companyId) => `/companies/${encodeURIComponent(companyId)}`

/**
 * One page of requests that are closed, the latest answer first.
 * @param {string} companyId
 * @param {{ cursor?: string | null }} [query]
 * @returns {Promise<{ items: import('./approvals.js').Approval[], nextCursor: string | null }>}
 */
export async function listDecisions(companyId, { cursor } = {}) {
  const data = await api.get(withQuery(`${base(companyId)}/decisions`, { cursor }))
  return { items: data.decisions, nextCursor: data.next_cursor }
}

/**
 * @param {string} companyId
 * @returns {Promise<{ policies: Rule[], actions: Action[], currency: string }>}
 */
export function getRules(companyId) {
  return api.get(`${base(companyId)}/policies`)
}

/**
 * Make or replace the rule for everyone. Waiting requests that it forbids are closed.
 * @param {string} companyId
 * @param {Pick<Rule, 'tool_key' | 'rule' | 'limit_amount_minor' | 'limit_quantities'>} rule
 * @returns {Promise<Rule>}
 */
export function setRule(companyId, rule) {
  return api.put(`${base(companyId)}/policies`, rule)
}
