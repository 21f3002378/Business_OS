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

/**
 * @typedef {object} InsightRow
 * @property {string} name
 * @property {number} value money in paise, a count or days, as the unit says
 * @property {number | null} before the same in the time before, if there are records
 * @property {string | null} note
 */

/**
 * @typedef {object} Insight a number that fits this kind of business
 * @property {string} key
 * @property {string} label
 * @property {'money' | 'count' | 'days'} unit
 * @property {string | null} since
 * @property {boolean} enough false: too little to say
 * @property {string | null} why_not
 * @property {InsightRow[]} rows
 */

/**
 * Only for the owner.
 * @param {string} companyId
 * @returns {Promise<{ currency: string, insights: Insight[] }>}
 */
export function getInsights(companyId) {
  return api.get(`/companies/${encodeURIComponent(companyId)}/insights`)
}

/**
 * What came in, what went out and what is left over, in a month or a quarter.
 * @param {string} companyId
 * @param {string} period "month:0" is this month, "quarter:1" the quarter before this one
 */
export function getReport(companyId, period) {
  const [kind, back] = period.split(':')
  return api.get(
    `/companies/${encodeURIComponent(companyId)}/report?kind=${encodeURIComponent(kind)}&back=${encodeURIComponent(back)}`,
  )
}
