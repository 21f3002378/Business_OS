/** Quotes and jobs in the owner's words. */

import { formatMoney } from '@/lib/format.js'

/** When each part of a quote is paid. */
export const PART_LABELS = {
  start: 'Before the start',
  middle: 'When half of the work is done',
  end: 'When the work is finished',
}

const STAGES = {
  reading: { label: 'Being read', severity: 'info' },
  waiting_for_client: { label: 'Waiting for the client', severity: 'secondary' },
  needs_owner: { label: 'For you to look at', severity: 'warn' },
  new: { label: 'New', severity: 'info' },
  preparing: { label: 'Quote in work', severity: 'info' },
  needs_help: { label: 'Needs help', severity: 'warn' },
  to_approve: { label: 'Needs your approval', severity: 'warn' },
  quoted: { label: 'Waits for the client', severity: 'secondary' },
  declined: { label: 'Client said no', severity: 'secondary' },
  replaced: { label: 'No quote now', severity: 'secondary' },
  job: { label: 'Job is running', severity: 'success' },
  finished: { label: 'Work is done', severity: 'success' },
}

/**
 * @param {import('@/api/clientWork.js').Enquiry} enquiry
 * @returns {{ label: string, severity: string }} for a Tag
 */
export function stageOf({ stage, quote }) {
  if (stage === 'quoted' && quote?.too_old) return { label: 'Quote too old', severity: 'warn' }
  return STAGES[stage] ?? { label: stage, severity: 'secondary' }
}

/**
 * Who asked for an internal order and for which team, in one line (S45-12). The names come from
 * the API; a chain that cannot be read is "another team".
 * @param {import('@/api/clientWork.js').Asked} asked
 */
export function askedLine({ for_team: forTeam, asked_by: by, by_owner: byOwner, known }) {
  const who = byOwner
    ? 'you'
    : known && by.name
      ? by.team
        ? `${by.name} (${by.team})`
        : by.name
      : 'another team'
  return forTeam.team ? `Asked by ${who} for the ${forTeam.team} team` : `Asked by ${who}`
}

/**
 * How often to look again: quickly while employees work, slowly while something waits for
 * somebody. Null when nothing changes by itself.
 * @param {import('@/api/clientWork.js').Enquiry[] | null} enquiries
 * @returns {number | null} milliseconds
 */
export function lookAgainIn(enquiries) {
  const some = enquiries ?? []
  if (some.some(({ stage }) => ['preparing', 'reading'].includes(stage))) return 3_000
  const invoices = some.some(({ quote }) => quote?.parts.some((part) => part.invoice_asked))
  return invoices || some.some(({ stage }) => stage === 'to_approve') ? 10_000 : null
}

/**
 * "7 pages", "3 months" and only "2" for what is sold by the piece, as in the letter.
 * @param {string} quantity
 * @param {string} unit
 */
export function countOf(quantity, unit) {
  if (byThePiece(unit)) return quantity
  const plural = /^\p{L}{3,}$/u.test(unit) && quantity !== '1' && !unit.endsWith('s')
  return `${quantity} ${unit}${plural ? 's' : ''}`
}

/**
 * "₹800 per hour", or "₹12,000 each" for what is sold by the piece.
 * @param {import('@/api/clientWork.js').PriceItem} item
 * @param {string} currency
 */
export function priceFor(item, currency) {
  const price = formatMoney(item.price_minor, currency)
  return byThePiece(item.unit) ? `${price} each` : `${price} per ${item.unit}`
}

/** @param {string} unit */
function byThePiece(unit) {
  return ['each', 'piece', 'pcs'].includes(unit.toLowerCase())
}
