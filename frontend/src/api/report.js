/** An owner tells the people who run the app about a problem. */

import { api } from './client.js'

/**
 * Only the page and the owner's own words are sent; the browser is read from the request.
 * @param {string} page for example /work (no query, no ids)
 * @param {string} words
 * @returns {Promise<{ sent: boolean }>}
 */
export function sendReport(page, words) {
  return api.post('/report', { page, words })
}
