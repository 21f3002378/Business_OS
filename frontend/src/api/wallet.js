/** The wallet of an owner: credits left, what each piece of work cost, asking for more. */

import { api } from './client.js'

/**
 * @typedef {object} CreditsState
 * @property {boolean} on false until the admin switches credits on
 * @property {number} credits_left
 * @property {boolean} low below a fifth of what was there after the last recharge
 * @property {boolean} asked an open request for more
 * @property {Record<string, number>} prices credits for each kind of work
 * @property {number} [calls_today] AI calls used today by this owner
 * @property {number} [calls_allowed] AI calls allowed today (limit plus any bonus)
 * @property {number | null} [bonus]
 * @property {string | null} [bonus_until]
 */

/** @param {string} companyId @returns {Promise<CreditsState>} */
export const getCredits = (companyId) =>
  api.get(`/companies/${encodeURIComponent(companyId)}/credits`)

/** @returns {Promise<{ credits_left: number, entries: { kind: string, credits: number, note: string | null, company_id: string | null, at: string }[] }>} */
export const getEntries = () => api.get('/wallet/entries')

/** @param {string} [note] @returns {Promise<CreditsState>} */
export const askForCredits = (note) => api.post('/wallet/requests', { note })
