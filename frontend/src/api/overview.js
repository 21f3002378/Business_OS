/** What the home screen shows about one company. */

import { api } from './client.js'

/**
 * @typedef {object} KeyNumber
 * @property {string} key
 * @property {string} label
 * @property {'money' | 'count' | 'days'} unit money is in paise
 * @property {number | null} value null when there is no data yet
 * @property {string | null} note
 */

/** @typedef {{ currency: string, key_numbers: KeyNumber[] }} Overview */

/**
 * @param {string} companyId
 * @returns {Promise<Overview>}
 */
export function getOverview(companyId) {
  return api.get(`/companies/${encodeURIComponent(companyId)}/overview`)
}
