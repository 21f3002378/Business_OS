/** Hiring an AI employee with one sentence. */

import { api } from './client.js'

/**
 * @typedef {object} Hiring
 * @property {boolean} can_hire
 * @property {string | null} member_id who hires: the head of the company
 * @property {string[]} offers the work that somebody can be hired for
 */

/** @param {string} companyId */
const base = (companyId) => `/companies/${encodeURIComponent(companyId)}`

/**
 * @param {string} companyId
 * @returns {Promise<Hiring>}
 */
export function getHiring(companyId) {
  return api.get(`${base(companyId)}/hiring`)
}

/**
 * Nobody is hired by this: it leads to a request to the owner, or to the reason why nobody can
 * be hired. The same open wish twice gives the same task.
 * @param {string} companyId
 * @param {string} wish
 * @returns {Promise<import('./tasks.js').Task>}
 */
export function askToHire(companyId, wish) {
  return api.post(`${base(companyId)}/hires`, { wish })
}
