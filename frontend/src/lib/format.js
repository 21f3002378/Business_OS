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
