/** Stock of a company that uses the inventory pack. */

import { api, withQuery } from './client.js'

/**
 * Quantities are text, so no digit is lost on the way.
 * @typedef {object} Item
 * @property {string} id
 * @property {'material' | 'product'} kind
 * @property {string} name
 * @property {string} unit
 * @property {string} on_hand
 * @property {number | null} days_left null when it was not used in four weeks
 * @property {boolean} reorder
 * @property {number | null} reorder_days
 * @property {number | null} sale_price_minor
 */

/**
 * @typedef {object} Movement
 * @property {string} id
 * @property {string} moved_on
 * @property {string} quantity signed: in is positive, out is negative
 * @property {'sale' | 'purchase' | 'production' | 'adjustment'} reason
 * @property {string | null} note
 */

/** @param {string} companyId */
const base = (companyId) => `/companies/${encodeURIComponent(companyId)}/inventory`

/**
 * @param {string} companyId
 * @param {{ kind?: Item['kind'] | null, cursor?: string | null }} [query]
 * @returns {Promise<{ items: Item[], nextCursor: string | null }>}
 */
export async function listItems(companyId, query = {}) {
  const data = await api.get(withQuery(`${base(companyId)}/items`, query))
  return { items: data.items, nextCursor: data.next_cursor }
}

/**
 * Every change in one item's stock, newest first.
 * @param {string} companyId
 * @param {{ itemId: string, cursor?: string | null }} query
 * @returns {Promise<{ items: Movement[], nextCursor: string | null }>}
 */
export async function listMovements(companyId, { itemId, cursor }) {
  const path = `${base(companyId)}/items/${encodeURIComponent(itemId)}/movements`
  const data = await api.get(withQuery(path, { cursor }))
  return { items: data.movements, nextCursor: data.next_cursor }
}
