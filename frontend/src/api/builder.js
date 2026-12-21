/** The Company Builder: describe a business, answer questions, look at the proposal, create. */

import { api } from './client.js'

/**
 * @typedef {object} Question
 * @property {string} key
 * @property {'line' | 'department' | 'limit'} group
 * @property {string} text
 * @property {boolean | null} answer what the owner said before, if anything
 * @property {string[]} [lines] shown by hand only when one of these kinds is ticked
 */

/** @typedef {{ key: string, title: string, text: string }} Limit a rule that cannot be removed */

/**
 * @typedef {object} ProposedDepartment
 * @property {string} key
 * @property {string} name
 * @property {string} reason
 * @property {boolean} quoted the reason is in the owner's own words
 * @property {boolean} included
 * @property {boolean} always it cannot be left out
 * @property {string | null} without what is missing when it is left out
 * @property {Limit[]} limits the limits that come with it
 */

/**
 * @typedef {object} ProposedMember
 * @property {string} key
 * @property {string} name
 * @property {string} title
 * @property {string} department
 * @property {{ needs: string[], work: string[] }[]} jobs the first one counts whose departments
 *   are all there; without one, this employee is not created
 * @property {string[]} stops_without the processes that wait while nobody holds this post
 * @property {boolean} must only the CEO: always there
 */

/** @typedef {{ version: number, service: string, company: string, promises: string[] }} Terms */

/** @typedef {{ name: string | null, job: string, department: string | null }} Person */

/**
 * @typedef {object} Proposal
 * @property {string | null} company_name
 * @property {{ key: string, label: string }[]} lines
 * @property {ProposedDepartment[]} departments all we have; see `included`
 * @property {ProposedMember[]} members
 * @property {Person[]} people
 * @property {Limit[]} limits
 * @property {string[]} outside services the owner uses that BusinessOS cannot reach
 * @property {boolean} planned the owner has not started yet
 */

/**
 * @typedef {object} Plan
 * @property {string} company_id
 * @property {string} head_name who reads the text: the future head of the company
 * @property {'reading' | 'waiting' | 'unclear' | 'questions' | 'proposal' | 'created'} state
 * @property {string} description
 * @property {boolean} is_sample
 * @property {boolean} by_hand the owner ticks everything, and no AI reads the text
 * @property {boolean} ai_may_read
 * @property {boolean} ai_question the plan asks the owner whether the AI may read this company
 * @property {Terms | null} ai_terms
 * @property {string | null} problem why the AI cannot read the text now
 * @property {Question[]} questions
 * @property {Proposal | null} proposal
 */

/** @param {string} companyId */
const base = (companyId) => `/companies/${encodeURIComponent(companyId)}`

/**
 * The same text again gives the draft that is open already.
 * @param {{ text: string, isSample: boolean, byHand?: boolean, aiReads?: boolean | null, termsVersion?: number | null }} input
 * @returns {Promise<Plan>}
 */
export function startDraft({ text, isSample, byHand = false, aiReads = null, termsVersion = null }) {
  return api.post('/company-drafts', {
    text,
    is_sample: isSample,
    by_hand: byHand,
    ai_reads: aiReads,
    terms_version: termsVersion,
  })
}

/**
 * The text behind the first question of a real company, or null when no service asks for it.
 * @returns {Promise<Terms | null>}
 */
export function getFirstQuestion() {
  return api.get('/company-drafts/terms').then((terms) => terms || null)
}

/**
 * @param {string} companyId
 * @returns {Promise<Plan>}
 */
export function getPlan(companyId) {
  return api.get(`${base(companyId)}/plan`)
}

/**
 * Another description, or the same one for another try.
 * @param {string} companyId
 * @param {string} text
 * @returns {Promise<Plan>}
 */
export function describeAgain(companyId, text) {
  return api.post(`${base(companyId)}/plan/description`, { text })
}

/**
 * @param {string} companyId
 * @returns {Promise<Plan>}
 */
export function goOnByHand(companyId) {
  return api.post(`${base(companyId)}/plan/by-hand`)
}

/**
 * @param {string} companyId
 * @param {Record<string, boolean>} answers by question key
 * @returns {Promise<Plan>}
 */
export function sendAnswers(companyId, answers) {
  return api.post(`${base(companyId)}/plan/answers`, { answers })
}

/**
 * Create the company from what is on the screen. A second time gives the same company.
 * @param {string} companyId
 * @param {{ company_name: string, departments: string[], names: Record<string, string>,
 *   people: Person[] }} chosen
 * @returns {Promise<import('./companies.js').Company>}
 */
export function createFromPlan(companyId, chosen) {
  return api.post(`${base(companyId)}/plan/create`, chosen)
}

/** @param {string} companyId */
export function throwAway(companyId) {
  return api.post(`${base(companyId)}/plan/throw-away`)
}

/**
 * Whether this company is an empty sample that can be filled with made-up records.
 * @param {string} companyId
 * @returns {Promise<{ possible: boolean }>}
 */
export function getMadeUpRecords(companyId) {
  return api.get(`${base(companyId)}/made-up-records`)
}

/**
 * @param {string} companyId
 * @returns {Promise<import('./tasks.js').Task>}
 */
export function fillWithMadeUpRecords(companyId) {
  return api.post(`${base(companyId)}/made-up-records`)
}
