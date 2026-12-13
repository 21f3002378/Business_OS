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

/**
 * @typedef {object} Brief the CEO's summary of this morning
 * @property {string} task_id
 * @property {string} headline
 * @property {string} advice
 * @property {string} written_at
 */

/**
 * @typedef {object} Overview
 * @property {string} currency
 * @property {KeyNumber[]} key_numbers
 * @property {Brief | null} brief null until today's is written, and for staff
 * @property {string | null} next_brief_at null when nobody writes one here
 */

/**
 * @param {string} companyId
 * @returns {Promise<Overview>}
 */
export function getOverview(companyId) {
  return api.get(`/companies/${encodeURIComponent(companyId)}/overview`)
}
