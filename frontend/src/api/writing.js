/** Writing down what happened: say it back first, save once, take it back. Owner only. */

import { api, withQuery } from './client.js'

/**
 * @typedef {object} Question something the code cannot decide: is "Wax bar" the wax we have?
 * @property {string} key
 * @property {string} text
 * @property {{ value: string, label: string }[]} options
 */

/**
 * @typedef {object} Card what was understood of one thing. Nothing is saved by it.
 * @property {string} kind
 * @property {string} label
 * @property {string} sentence the words that the owner sees before saving
 * @property {string[]} notes
 * @property {Question[]} questions
 * @property {string[]} problems why it cannot be saved yet
 * @property {boolean} ready
 * @property {Record<string, unknown>} data
 */

/**
 * @typedef {object} Thing what the page sends for each thing
 * @property {string} kind
 * @property {Record<string, unknown>} data
 * @property {Record<string, string>} [answers]
 * @property {string} [seen] the sentence of the card that was seen (only for saving)
 */

/**
 * @typedef {object} Written one thing that was written down
 * @property {string} id
 * @property {string} group_id
 * @property {string} kind
 * @property {string} happened_on
 * @property {string | null} sentence what the owner said
 * @property {string} card what was saved, in words
 * @property {string[]} notes
 * @property {boolean} undone
 * @property {string | null} undone_because
 * @property {string} created_at
 */

/** @param {string} companyId */
const base = (companyId) => `/companies/${encodeURIComponent(companyId)}/written-down`

/**
 * What can be written down in this company, and the blanks of each kind.
 * @param {string} companyId
 * @returns {Promise<{ kinds: { key: string, label: string, fields: { name: string, label: string, kind: string, required: boolean, choices: string[] }[] }[] }>}
 */
export function getKinds(companyId) {
  return api.get(`${base(companyId)}/kinds`)
}

/**
 * Say back what was understood. Saves nothing.
 * @param {string} companyId
 * @param {Thing[]} things
 * @returns {Promise<{ cards: Card[], ready: boolean }>}
 */
export function lookAtWritten(companyId, things) {
  return api.post(`${base(companyId)}/look`, { things })
}

/**
 * Save what the owner saw. The same `group_id` counts once.
 * @param {string} companyId
 * @param {{ group_id: string, sentence: string | null, things: Thing[] }} body
 * @returns {Promise<{ items: Written[], new: boolean }>}
 */
export function saveWritten(companyId, body) {
  return api.post(base(companyId), body)
}

/**
 * @param {string} companyId
 * @param {{ cursor?: string | null }} [query]
 * @returns {Promise<{ items: Written[], next_cursor: string | null }>}
 */
export function listWritten(companyId, query = {}) {
  return api.get(withQuery(base(companyId), query))
}

/**
 * Take it back. Nothing is deleted.
 * @param {string} companyId
 * @param {string} writtenId
 * @param {string} because
 * @returns {Promise<Written>}
 */
export function undoWritten(companyId, writtenId, because) {
  return api.post(`${base(companyId)}/${encodeURIComponent(writtenId)}/undo`, { because })
}
