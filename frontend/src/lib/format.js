/** Money, quantities and dates as the owner reads them (Indian English). */

const LOCALE = 'en-IN'
const MINUS = '−'

/**
 * Paise as rupees: 12345650 is "₹1,23,456.50", 12345600 is "₹1,23,456".
 * @param {number} amountMinor whole paise
 * @param {string} [currency] ISO code
 * @returns {string}
 */
export function formatMoney(amountMinor, currency = 'INR') {
  const digits = amountMinor % 100 === 0 ? 0 : 2
  const text = new Intl.NumberFormat(LOCALE, {
    style: 'currency',
    currency,
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(Math.abs(amountMinor) / 100)
  return amountMinor < 0 ? `${MINUS}${text}` : text
}

/**
 * A stock quantity with its unit: ("1234.5", "kg") is "1,234.5 kg". The API sends
 * quantities as text, and they stay text here, so no digit is ever lost.
 * @param {string} quantity
 * @param {string} unit
 * @returns {string}
 */
export function formatQuantity(quantity, unit) {
  const [whole, part] = quantity.replace('-', '').split('.')
  const grouped = new Intl.NumberFormat(LOCALE).format(BigInt(whole))
  const sign = quantity.startsWith('-') ? MINUS : ''
  return `${sign}${grouped}${part ? `.${part}` : ''} ${unit}`
}

/**
 * The same with a plus sign for what came in.
 * @param {string} quantity
 * @param {string} unit
 */
export function formatChange(quantity, unit) {
  return `${quantity.startsWith('-') ? '' : '+'}${formatQuantity(quantity, unit)}`
}

/**
 * A calendar day, "2026-12-13", as "13 Dec 2026". It has no time zone, so it is
 * read and shown in UTC: the day never shifts.
 * @param {string} day
 * @returns {string}
 */
export function formatDay(day) {
  return new Intl.DateTimeFormat(LOCALE, {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(new Date(`${day}T00:00:00Z`))
}

/**
 * A moment on the user's own clock: "at 9:41 am" today, "on 14 Dec at 8:00 am" otherwise.
 * @param {string} moment ISO date and time
 * @param {Date} [now]
 * @returns {string}
 */
export function formatMoment(moment, now = new Date()) {
  const date = new Date(moment)
  const time = new Intl.DateTimeFormat(LOCALE, { hour: 'numeric', minute: '2-digit' }).format(date)
  if (date.toDateString() === now.toDateString()) return `at ${time}`
  const day = new Intl.DateTimeFormat(LOCALE, { day: 'numeric', month: 'short' }).format(date)
  return `on ${day} at ${time}`
}

/**
 * What the AI cost: millionths of a US dollar, usually less than a cent.
 * @param {number} micros
 * @returns {string}
 */
export function formatMicros(micros) {
  return `$${(micros / 1_000_000).toFixed(4)}`
}

/**
 * @param {number} days
 * @returns {string}
 */
export function formatDays(days) {
  return `${new Intl.NumberFormat(LOCALE).format(days)} ${days === 1 ? 'day' : 'days'}`
}

/**
 * @param {number} count
 * @returns {string}
 */
export function formatCount(count) {
  return new Intl.NumberFormat(LOCALE).format(count)
}

/**
 * How many days after the agreed day a sale is still not paid, counted today and not on the
 * day a text was written, so that every card of the app says the same (S29-12).
 * @param {string} since the day of the sale, "2026-12-03"
 * @param {number} agreedDays
 * @param {Date} [now]
 * @returns {number}
 */
export function daysLateNow(since, agreedDays, now = new Date()) {
  const today = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate())
  const sold = Date.parse(`${since}T00:00:00Z`)
  return Math.max(0, Math.round((today - sold) / 86_400_000) - agreedDays)
}

/**
 * "1 AI call", "2 AI calls": the noun follows the number.
 * @param {number} count
 * @param {string} one
 * @param {string} [many]
 * @returns {string}
 */
export function plural(count, one, many = `${one}s`) {
  return `${new Intl.NumberFormat(LOCALE).format(count)} ${count === 1 ? one : many}`
}
