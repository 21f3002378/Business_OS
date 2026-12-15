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

/**
 * @typedef {'goods' | 'stock' | 'sellers' | 'prices'} GoodsKind
 *
 * @typedef {object} GoodsLine
 * @property {number} line
 * @property {string} name
 * @property {string | null} unit
 * @property {number | null} price_minor
 * @property {number | null} old_price_minor
 * @property {string | null} kind
 * @property {string | null} count
 * @property {string | null} on
 * @property {string | null} phone
 * @property {string | null} what
 * @property {'new' | 'same' | 'changes'} action
 *
 * @typedef {object} ImportBatch
 * @property {string} id
 * @property {GoodsKind} kind
 * @property {'saved' | 'undone'} status
 * @property {string} summary
 * @property {string} created_at
 *
 * @typedef {object} GoodsLook
 * @property {GoodsKind} kind
 * @property {string} currency
 * @property {{ written: string, label: string | null }[]} columns
 * @property {GoodsLine[]} lines
 * @property {{ line: number, text: string }[]} problems
 * @property {number} new
 * @property {ImportBatch | null} batch set after saving
 */

/**
 * What the app understands of a table of goods, stock, sellers or prices. Saves nothing.
 * @param {string} companyId @param {GoodsKind} kind @param {string} text
 * @returns {Promise<GoodsLook>}
 */
export function lookAtGoods(companyId, kind, text) {
  return api.post(`${base(companyId)}/${kind}/look`, { text })
}

/**
 * All of it or nothing. The same table again adds nothing.
 * @param {string} companyId @param {GoodsKind} kind @param {string} text
 * @returns {Promise<GoodsLook>}
 */
export function saveGoods(companyId, kind, text) {
  return api.post(`${base(companyId)}/${kind}`, { text })
}

/** @param {string} companyId @returns {Promise<{ batches: ImportBatch[] }>} */
export function listImports(companyId) {
  return api.get(`${base(companyId)}s`)
}

/**
 * Take an import back, when nothing was used or changed after it.
 * @param {string} companyId @param {string} batchId @returns {Promise<ImportBatch>}
 */
export function undoImport(companyId, batchId) {
  return api.post(`${base(companyId)}/${encodeURIComponent(batchId)}/undo`)
}
