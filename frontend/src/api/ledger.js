/** Money: totals, who owes what, and the entries behind them. */

import { api, withQuery } from './client.js'

/**
 * Amounts are whole paise.
 * @typedef {object} LedgerSummary
 * @property {string} currency
 * @property {number} cash_minor
 * @property {number} held_minor part of the cash that belongs to customers until delivery
 * @property {number} yours_minor
 * @property {number} owed_to_you_minor
 * @property {number} promised_minor
 * @property {{ contact_id: string, name: string, owed_to_you_minor: number }[]} customers
 */

/** @typedef {'income' | 'expense' | 'commitment' | 'receivable' | 'advance_earned'} LedgerKind */

/**
 * @typedef {object} LedgerEntry
 * @property {string} id
 * @property {string} entry_date
 * @property {LedgerKind} kind
 * @property {string} category
 * @property {number} amount_minor always positive
 * @property {string} description
 * @property {string | null} contact_name
 * @property {string | null} reference
 * @property {'posted' | 'cancelled'} status
 */

/** @param {string} companyId */
const base = (companyId) => `/companies/${encodeURIComponent(companyId)}/ledger`

/**
 * @param {string} companyId
 * @returns {Promise<LedgerSummary>}
 */
export function getLedgerSummary(companyId) {
  return api.get(`${base(companyId)}/summary`)
}

/**
 * One page of entries, newest first.
 * @param {string} companyId
 * @param {{ kind?: LedgerKind | null, cursor?: string | null }} [query]
 * @returns {Promise<{ items: LedgerEntry[], nextCursor: string | null }>}
 */
export async function listLedgerEntries(companyId, query = {}) {
  const data = await api.get(withQuery(base(companyId), query))
  return { items: data.entries, nextCursor: data.next_cursor }
}

/**
 * @typedef {object} OpenBill something a customer still has to pay
 * @property {string} id
 * @property {string} contact_name
 * @property {string | null} reference for example "Invoice 3"
 * @property {string} description
 * @property {string} entry_date
 * @property {number} amount_minor
 * @property {number} open_minor
 * @property {string} pay_by
 * @property {boolean} is_late
 */

/**
 * Every bill that is not fully paid, the one that should have been paid first on top.
 * @param {string} companyId
 * @returns {Promise<{ currency: string, bills: OpenBill[] }>}
 */
export function listOpenBills(companyId) {
  return api.get(`${base(companyId)}/open-bills`)
}

/**
 * The owner saw the money. The same `request_id` counts once.
 * @param {string} companyId
 * @param {string} billId
 * @param {{ amount_minor: number, on: string, request_id: string }} payment
 * @returns {Promise<LedgerEntry>}
 */
export function moneyCameIn(companyId, billId, payment) {
  return api.post(`${base(companyId)}/open-bills/${encodeURIComponent(billId)}/payments`, payment)
}

/**
 * Money that came in this month, for each way it came (`paid_by` null: nobody said how).
 * @param {string} companyId
 * @returns {Promise<{ currency: string, total_minor: number, ways: { paid_by: string | null, amount_minor: number }[] }>}
 */
export function getMoneyInWays(companyId) {
  return api.get(`${base(companyId)}/money-in-ways`)
}
