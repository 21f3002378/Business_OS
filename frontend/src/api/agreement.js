/** The owner's agreement that an AI service may read what is in a real company. */

import { api } from './client.js'

/**
 * @typedef {object} Agreement
 * @property {boolean} needed false: no AI service asks for it here
 * @property {boolean} agreed
 * @property {string | null} agreed_at
 * @property {{ version: number, service: string, company: string, promises: string[],
 *   links: { label: string, url: string }[] } | null} terms
 */

/** @param {string} companyId */
const path = (companyId) => `/companies/${encodeURIComponent(companyId)}/ai-agreement`

/**
 * @param {string} companyId
 * @returns {Promise<Agreement>}
 */
export function getAgreement(companyId) {
  return api.get(path(companyId))
}

/**
 * @param {string} companyId
 * @param {{ agreed: boolean, version: number }} answer the version of the text that was read
 * @returns {Promise<Agreement>}
 */
export function setAgreement(companyId, answer) {
  return api.put(path(companyId), answer)
}
