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
 * @property {boolean} internal
 * @property {Asked | null} [asked] who asked for an internal order, and of which team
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
 * @typedef {object} Who
 * @property {string | null} member_id
 * @property {string | null} name
 * @property {string | null} title
 * @property {string | null} team_id the department
 * @property {string | null} team
 */

/**
 * Who asked for an internal order, read from the run chain (S45-12). No amount.
 * @typedef {object} Asked
 * @property {Who} for_team the leader of the work and their department
 * @property {Who} asked_by the leader who asked; empty when it is not known
 * @property {boolean} by_owner the owner's press started the work
 * @property {boolean} known false: asked by another team that cannot be read
 */

/**
 * @typedef {Asked & { enquiry_id: string, title: string, stage: Stage, asked_on: string }}
 *   Between one internal order in the rooms of the office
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

/**
 * @typedef {object} Delivery
 * @property {string} id
 * @property {number} round
 * @property {string} label "First cut", "Changes, round 1"
 * @property {string} text the message for the client, to copy
 * @property {boolean} plain code wrote the text because the AI could not
 * @property {string} link
 * @property {'drafted' | 'sent' | 'ok' | 'changes' | 'no_answer'} state
 * @property {string | null} sent_on
 * @property {string | null} answered_on
 * @property {string} client_words
 * @property {string | null} sorted_as ok, changes, question, complaint, not_sure
 * @property {string} nudge a reminder text, when the client did not answer
 * @property {number} waiting_days
 */

/**
 * @typedef {object} DeliveryPanel
 * @property {string | null} quote_id
 * @property {number} rounds_included
 * @property {boolean} can_deliver_now
 * @property {Delivery[]} deliveries
 */

const delivery = (companyId, id, what) =>
  `${base(companyId)}/deliveries/${encodeURIComponent(id)}/${what}`

/**
 * The finished work of a job and the rounds after it.
 * @param {string} companyId
 * @param {string} enquiryId
 * @returns {Promise<DeliveryPanel>}
 */
export function getDelivery(companyId, enquiryId) {
  return api.get(`${base(companyId)}/enquiries/${encodeURIComponent(enquiryId)}/delivery`)
}

/**
 * The owner says that the work is finished, so the message is written.
 * @param {string} companyId
 * @param {string} quoteId
 * @returns {Promise<DeliveryPanel>}
 */
export function deliverNow(companyId, quoteId) {
  return api.post(`${base(companyId)}/quotes/${encodeURIComponent(quoteId)}/deliver-now`, {})
}

/**
 * The owner sent the message to the client. The app sends nothing.
 * @param {string} companyId
 * @param {string} id
 * @param {{ text?: string, link?: string }} [body]
 * @returns {Promise<DeliveryPanel>}
 */
export function deliverySent(companyId, id, body = {}) {
  return api.post(delivery(companyId, id, 'sent'), body)
}

/**
 * What the client wrote back, pasted by the owner.
 * @param {string} companyId
 * @param {string} id
 * @param {string} text
 * @returns {Promise<DeliveryPanel>}
 */
export function deliveryAnswer(companyId, id, text) {
  return api.post(delivery(companyId, id, 'answer'), { text })
}

/**
 * The client said yes to the finished work; the owner writes it down.
 * @param {string} companyId
 * @param {string} id
 * @returns {Promise<DeliveryPanel>}
 */
export function deliveryOk(companyId, id) {
  return api.post(delivery(companyId, id, 'client-ok'), {})
}

/**
 * The client wants changes: the editor gets the work at once. More rounds than the quote has:
 * the owner says free, or the amount that is added to the last bill.
 * @param {string} companyId
 * @param {string} id
 * @param {{ free?: boolean, extra_minor?: number }} [body]
 * @returns {Promise<DeliveryPanel>}
 */
export function deliveryChanges(companyId, id, body = {}) {
  return api.post(delivery(companyId, id, 'changes'), body)
}

/**
 * @typedef {object} SupportItem
 * @property {string} id
 * @property {string} client
 * @property {string} text
 * @property {string} written_on
 * @property {string | null} sorted_as
 * @property {boolean} for_the_owner the owner reads it; no answer was written
 * @property {string | null} answer
 * @property {boolean} not_known
 * @property {'open' | 'answered' | 'sent' | 'done'} state
 */

/**
 * What clients wrote after the sale, newest first.
 * @param {string} companyId
 * @returns {Promise<{ items: SupportItem[] }>}
 */
export function listSupport(companyId) {
  return api.get(`${base(companyId)}/support`)
}

/**
 * Paste what a client wrote. Code decides who gets it.
 * @param {string} companyId
 * @param {string} contactId
 * @param {string} text
 * @returns {Promise<{ to: 'delivery' | 'order' | 'support', id: string }>}
 */
export function addSupport(companyId, contactId, text) {
  return api.post(`${base(companyId)}/support`, { contact_id: contactId, text })
}

/**
 * The owner sent the answer ("sent"), or dealt with the message ("done").
 * @param {string} companyId
 * @param {string} id
 * @param {'sent' | 'done'} state
 * @returns {Promise<{ items: SupportItem[] }>}
 */
export function markSupport(companyId, id, state) {
  return api.post(`${base(companyId)}/support/${encodeURIComponent(id)}/mark`, { state })
}

/**
 * Work one team asked of another; with a department only what was asked of it or by it.
 * @param {string} companyId
 * @param {string | null} [departmentId]
 * @returns {Promise<{ orders: Between[] }>}
 */
export function listInternalOrders(companyId, departmentId = null) {
  const path = `/companies/${encodeURIComponent(companyId)}/internal-orders`
  return api.get(withQuery(path, { department_id: departmentId }))
}
