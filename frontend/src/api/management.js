/** The weekly look: the CEO's cards, the owner's presses, "Look now" (S45-06, D274, D281). Owner only. */

import { api, withQuery } from './client.js'

/**
 * One card of the weekly look. Code wrote every word and number of it (D273).
 * @typedef {object} Proposal
 * @property {string} id
 * @property {'add_team' | 'add_post' | 'switch_on' | 'switch_off' | 'change_setting'} kind
 * @property {string} target a team key, a post key, a rule key or workflow.setting
 * @property {string} title
 * @property {string[]} reasons code's fact sentences, each with its number
 * @property {number | null} credits_a_month
 * @property {{ before: unknown, after: unknown } | null} value for a setting
 * @property {boolean} by_code code chose it: the model's answer stayed wrong
 * @property {string} week_of
 * @property {'open' | 'done' | 'not_now' | 'outdated'} state
 * @property {boolean} later put aside with "Later"; still open
 * @property {string} button the words of the one main button
 * @property {'team' | 'post' | null} opens the press opens that card
 * @property {string} created_at
 */

/**
 * The result of the weekly look's task (`org.manage`).
 * @typedef {object} ManagementWeek
 * @property {string} headline
 * @property {string[]} proposal_ids the cards this look made
 * @property {boolean} by_code
 * @property {string | null} week_of
 * @property {{ team: string, lines: string[] }[]} health
 * @property {string[]} numbers the week's numbers, in code's sentences
 */

/**
 * @typedef {object} DoResult
 * @property {Proposal} proposal
 * @property {boolean} done true: the switch or the setting was changed
 * @property {'team' | 'post' | null} opens open that card with the proposal's id
 * @property {string} target
 */

/** @param {string} companyId */
const base = (companyId) => `/companies/${encodeURIComponent(companyId)}/management`

/**
 * @param {string} companyId
 * @param {'open' | 'done' | 'not_now' | 'outdated'} [state]
 * @returns {Promise<{ proposals: Proposal[], has_weekly_look: boolean }>}
 */
export const listProposals = (companyId, state = 'open') =>
  api.get(withQuery(`${base(companyId)}/proposals`, { state }))

/** @param {string} companyId @param {string} proposalId */
const card = (companyId, proposalId) =>
  `${base(companyId)}/proposals/${encodeURIComponent(proposalId)}`

/**
 * The card's main button. A card that was answered already answers 409.
 * @param {string} companyId
 * @param {string} proposalId
 * @returns {Promise<DoResult>}
 */
export const doProposal = (companyId, proposalId) =>
  api.post(`${card(companyId, proposalId)}/do`, {})

/**
 * "Not now": the card is put away, and the same is not proposed for a few weeks.
 * @param {string} companyId
 * @param {string} proposalId
 * @returns {Promise<Proposal>}
 */
export const notNow = (companyId, proposalId) =>
  api.post(`${card(companyId, proposalId)}/not-now`, {})

/**
 * "Later": the card stays open, under the others.
 * @param {string} companyId
 * @param {string} proposalId
 * @returns {Promise<Proposal>}
 */
export const later = (companyId, proposalId) =>
  api.post(`${card(companyId, proposalId)}/later`, {})

/**
 * "Look now": the weekly look starts at once, at most once a day.
 * @param {string} companyId
 * @returns {Promise<{ task_id: string, started: boolean }>}
 */
export const lookNow = (companyId) => api.post(`${base(companyId)}/start`, {})

/**
 * "Start the weekly look", for a company made before it existed. A second press does nothing.
 * @param {string} companyId
 * @returns {Promise<{ work_added: boolean, installed: boolean }>}
 */
export const startWeeklyLook = (companyId) => api.post(`${base(companyId)}/set-up`, {})
