/** Customers and unpaid bills from a table, for a real company. */

import { api } from './client.js'

/**
 * @typedef {object} ImportLine
 * @property {number} line as in the spreadsheet, with the names of the columns as line 1
 * @property {string} name
 * @property {string | null} phone
 * @property {string | null} email
 * @property {number | null} amount_minor
 * @property {string | null} on
 * @property {string | null} reference
 * @property {string | null} what
 * @property {boolean} customer_is_new
 * @property {boolean | null} bill_is_new null: this customer owes nothing
 */

/**
 * @typedef {object} ImportLook
 * @property {string} currency
 * @property {{ written: string, label: string | null }[]} columns a column without a label is
 *   left out
 * @property {ImportLine[]} lines
 * @property {{ line: number, text: string }[]} problems with one of these nothing is saved
 * @property {number} new_customers
 * @property {number} new_bills
 * @property {number} total_minor
 */

/** @param {string} companyId */
const base = (companyId) => `/companies/${encodeURIComponent(companyId)}/import`

/**
 * What the app understands of the table. Nothing is saved.
 * @param {string} companyId
 * @param {string} text
 * @returns {Promise<ImportLook>}
 */
export function lookAtTable(companyId, text) {
  return api.post(`${base(companyId)}/look`, { text })
}

/**
 * All of it or nothing. The same table again adds nothing.
 * @param {string} companyId
 * @param {string} text
 * @returns {Promise<ImportLook>}
 */
export function saveTable(companyId, text) {
  return api.post(base(companyId), { text })
}
