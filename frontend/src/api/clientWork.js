/** Enquiries, quotes and jobs of a company that works for clients (the client work pack). */

import { api, withQuery } from './client.js'

/**
 * @typedef {object} PriceItem
 * @property {string} id
 * @property {string} name
 * @property {string} unit what is counted: "each", "page", "month"
 * @property {number} price_minor
 * @property {'active' | 'archived'} status
 */

/**
 * Quantities are text, so no digit is lost on the way.
 * @typedef {object} QuoteLine
 * @property {string} name
 * @property {string} unit
 * @property {string} quantity
 * @property {number} price_minor
 * @property {number} total_minor
 * @property {boolean} [assumed] the client gave no number, so it is 1
 */

/**
 * @typedef {object} JobPart
 * @property {string} id
 * @property {'start' | 'middle' | 'end'} key
 * @property {number} amount_minor
 * @property {string | null} done_on
 * @property {boolean} is_next the owner can say now that this is done
 * @property {number | null} invoice_number
 * @property {string | null} invoiced_on
 * @property {string | null} invoice_text
 * @property {boolean} invoice_asked it is being prepared, or waits for a yes
 * @property {string | null} bill_id
 * @property {string | null} client_ok_on the day the client said yes to this part
 * @property {boolean} waits_for_client done, and the next part waits for the client's yes
 * @property {number | null} open_minor what is still to be paid of this invoice
 */

/**
 * @typedef {object} Quote
 * @property {string} id
 * @property {number} number
 * @property {'sent' | 'accepted' | 'declined' | 'replaced'} status
 * @property {string} quoted_on
 * @property {string} valid_until
 * @property {boolean} too_old
 * @property {string | null} answered_on
 * @property {number} discount_percent
 * @property {number} total_minor
 * @property {'before' | 'parts' | 'after'} payment_way
 * @property {string | null} follow_up a text to send when nobody answered for some days
 * @property {string} letter
 * @property {QuoteLine[]} lines
 * @property {JobPart[]} parts
 */

/**
 * @typedef {'reading' | 'waiting_for_client' | 'needs_owner' | 'new' | 'preparing' | 'needs_help' | 'to_approve' | 'quoted' | 'declined' |
 *   'replaced' | 'job' | 'finished'} Stage
 */

/**
 * @typedef {object} Enquiry
 * @property {string} id
 * @property {string} contact_id
 * @property {string} client
 * @property {string} text
 * @property {string} received_on
 * @property {Stage} stage
 * @property {string | null} task_id the open work on a quote
 * @property {{ task_id: string, reason: string | null } | null} stuck
 * @property {Quote | null} quote the newest one
 * @property {Order | null} order what the Receptionist read from the texts
 * @property {{ id: string, by: 'client' | 'business', text: string, written_on: string }[]} messages
 */

/**
 * @typedef {object} Order
 * @property {'reading' | 'waiting_for_client' | 'complete' | 'needs_owner'} state
 * @property {string} form_key
 * @property {number} form_version
 * @property {{ key: string, label: string, words: string, value: unknown, by: string }[]} details
 * @property {{ key: string, label: string }[]} missing
 * @property {{ key: string, text: string }[]} questions
 * @property {string} questions_text one text for the client, to copy
 * @property {boolean} questions_sent
 * @property {string} for_the_owner
 * @property {string | null} reason
 * @property {string} language
 */

/** @param {string} companyId */
const base = (companyId) => `/companies/${encodeURIComponent(companyId)}/client-work`

/**
 * @param {string} companyId
 * @returns {Promise<{ currency: string, items: PriceItem[] }>}
 */
export function getPriceList(companyId) {
  return api.get(`${base(companyId)}/price-list`)
}

/**
 * @param {string} companyId
 * @param {{ name: string, unit: string, price_minor: number }} item
 * @returns {Promise<PriceItem>}
 */
export function addPriceItem(companyId, item) {
  return api.post(`${base(companyId)}/price-list`, item)
}

/**
 * @param {string} companyId
 * @param {string} itemId
 * @param {Partial<PriceItem>} changes
 * @returns {Promise<PriceItem>}
 */
export function changePriceItem(companyId, itemId, changes) {
  return api.patch(`${base(companyId)}/price-list/${encodeURIComponent(itemId)}`, changes)
}

/**
 * One page, newest first, with what the whole page needs to know.
 * @param {string} companyId
 * @param {{ cursor?: string | null, limit?: number }} [query]
 * @returns {Promise<{ currency: string, ai_reads: boolean, enquiries: Enquiry[],
 *   next_cursor: string | null }>}
 */
export function listEnquiries(companyId, { cursor, limit } = {}) {
  const query = { cursor, limit: limit ? String(limit) : null }
  return api.get(withQuery(`${base(companyId)}/enquiries`, query))
}

/**
 * @param {string} companyId
 * @param {{ new_client: { name: string, phone: string | null, email: string | null },
 *   text: string, request_id: string }} enquiry the same request_id gives the same enquiry
 * @returns {Promise<Enquiry>}
 */
export function addEnquiry(companyId, enquiry) {
  return api.post(`${base(companyId)}/enquiries`, enquiry)
}

/**
 * @param {string} companyId
 * @param {string} enquiryId
 * @param {{ item_id: string, quantity: string }[] | null} [lines] chosen by the owner; without
 *   them an employee reads the text
 * @returns {Promise<Enquiry>}
 */
export function prepareQuote(companyId, enquiryId, lines = null, paymentWay = 'parts') {
  return api.post(`${base(companyId)}/enquiries/${encodeURIComponent(enquiryId)}/quote`, {
    lines,
    payment_way: paymentWay,
  })
}

/**
 * The client said yes to a part of the work that is done; the next part may start.
 * @param {string} companyId
 * @param {string} partId
 * @returns {Promise<Enquiry>}
 */
export function clientSaidYes(companyId, partId) {
  return api.post(`${base(companyId)}/parts/${encodeURIComponent(partId)}/client-yes`, {})
}

/**
 * @typedef {object} RepeatingBill
 * @property {string} id
 * @property {string} contact_id
 * @property {string} client
 * @property {string} title
 * @property {number} amount_minor
 * @property {number} day_of_month
 * @property {string} starts_on
 * @property {string | null} ends_on
 * @property {boolean} paused
 * @property {string | null} last_month
 */

/**
 * @param {string} companyId
 * @returns {Promise<{ bills: RepeatingBill[] }>}
 */
export function listRepeatingBills(companyId) {
  return api.get(`${base(companyId)}/repeating-bills`)
}

/**
 * @param {string} companyId
 * @param {{ contact_id: string, title: string, amount_minor: number, day_of_month: number }} bill
 * @returns {Promise<RepeatingBill>}
 */
export function addRepeatingBill(companyId, bill) {
  return api.post(`${base(companyId)}/repeating-bills`, bill)
}

/**
 * @param {string} companyId
 * @param {string} billId
 * @param {'pause' | 'resume' | 'end'} what
 * @returns {Promise<RepeatingBill>}
 */
export function changeRepeatingBill(companyId, billId, what) {
  return api.post(`${base(companyId)}/repeating-bills/${encodeURIComponent(billId)}/${what}`)
}

/**
 * @param {string} companyId
 * @param {string} quoteId
 * @param {{ answer: 'accepted' | 'declined', even_if_late?: boolean }} answer
 * @returns {Promise<Enquiry>}
 */
export function answerQuote(companyId, quoteId, answer) {
  return api.post(`${base(companyId)}/quotes/${encodeURIComponent(quoteId)}/answer`, answer)
}

/**
 * @param {string} companyId
 * @param {string} partId
 * @returns {Promise<Enquiry>}
 */
export function markPartDone(companyId, partId) {
  return api.post(`${base(companyId)}/parts/${encodeURIComponent(partId)}/done`)
}

/**
 * Once more, for example after a no to the first one.
 * @param {string} companyId
 * @param {string} partId
 * @returns {Promise<Enquiry>}
 */
export function prepareInvoice(companyId, partId) {
  return api.post(`${base(companyId)}/parts/${encodeURIComponent(partId)}/invoice`)
}

/**
 * @typedef {object} Piece one piece of the work of a job
 * @property {string} id
 * @property {number} position
 * @property {string} title
 * @property {string} skill
 * @property {number} days
 * @property {string | null} after_id
 * @property {'planned' | 'given' | 'done'} status
 * @property {string | null} person_id
 * @property {string | null} person_name
 * @property {string | null} starts_on
 * @property {string | null} due_on
 * @property {string} source
 * @property {string | null} work_status given, started, handed_in, sent_back, done
 * @property {string | null} task_id the work of the person
 * @property {boolean} late
 */

/**
 * @typedef {object} Pieces
 * @property {string} quote_id
 * @property {Piece[]} pieces
 * @property {{ id: string, name: string, title: string }[]} people
 * @property {boolean} can_split an AI product manager holds the post
 */

/**
 * @param {string} companyId
 * @param {string} quoteId
 * @returns {Promise<Pieces>}
 */
export function getPieces(companyId, quoteId) {
  return api.get(`${base(companyId)}/quotes/${encodeURIComponent(quoteId)}/pieces`)
}

/**
 * The owner writes the plan. Nobody gets work from this.
 * @param {string} companyId
 * @param {string} quoteId
 * @param {{ title: string, days: number, skill?: string, after?: number | null }[]} pieces
 * @returns {Promise<Pieces>}
 */
export function savePieces(companyId, quoteId, pieces) {
  return api.put(`${base(companyId)}/quotes/${encodeURIComponent(quoteId)}/pieces`, { pieces })
}

/**
 * Ask the product manager for a proposal; it appears in the plan when it is ready.
 * @param {string} companyId
 * @param {string} quoteId
 * @param {string} words
 * @returns {Promise<{ task_id: string }>}
 */
export function splitJob(companyId, quoteId, words) {
  return api.post(`${base(companyId)}/quotes/${encodeURIComponent(quoteId)}/pieces/split`, {
    words,
  })
}

/**
 * "Yes, give the work".
 * @param {string} companyId
 * @param {string} quoteId
 * @returns {Promise<Pieces>}
 */
export function givePieces(companyId, quoteId) {
  return api.post(`${base(companyId)}/quotes/${encodeURIComponent(quoteId)}/pieces/give`)
}

/**
 * @param {string} companyId
 * @param {string} quoteId
 * @param {string} pieceId
 * @param {string | null} personId
 * @returns {Promise<Pieces>}
 */
export function choosePieceOwner(companyId, quoteId, pieceId, personId) {
  return api.patch(
    `${base(companyId)}/quotes/${encodeURIComponent(quoteId)}/pieces/${encodeURIComponent(pieceId)}`,
    { person_id: personId },
  )
}

/**
 * The customers of the company, by name, for choosing whom a monthly bill is for.
 * @param {string} companyId
 * @returns {Promise<{ contacts: { id: string, name: string }[] }>}
 */
export function listCustomers(companyId) {
  return api.get(
    withQuery(`/companies/${encodeURIComponent(companyId)}/contacts`, {
      kind: 'customer',
      status: 'active',
      limit: 100,
    }),
  )
}

/**
 * The client answered the questions: the owner pastes the text. The Receptionist reads it again.
 * @param {string} companyId
 * @param {string} enquiryId
 * @param {string} text
 * @returns {Promise<Enquiry>}
 */
export function addClientAnswer(companyId, enquiryId, text) {
  return api.post(`${base(companyId)}/enquiries/${encodeURIComponent(enquiryId)}/answers`, { text })
}

/**
 * The owner says that the questions were sent. The app sends nothing.
 * @param {string} companyId
 * @param {string} enquiryId
 * @returns {Promise<Enquiry>}
 */
export function questionsSent(companyId, enquiryId) {
  return api.post(`${base(companyId)}/enquiries/${encodeURIComponent(enquiryId)}/questions-sent`, {})
}

/**
 * Correct one detail of the order by hand. Empty words take the detail away.
 * @param {string} companyId
 * @param {string} enquiryId
 * @param {string} field
 * @param {string} words
 * @returns {Promise<Enquiry>}
 */
export function changeOrderDetail(companyId, enquiryId, field, words) {
  return api.put(
    `${base(companyId)}/enquiries/${encodeURIComponent(enquiryId)}/order/${encodeURIComponent(field)}`,
    { words },
  )
}
