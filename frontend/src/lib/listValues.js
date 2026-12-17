/** How the values of a list are written for reading, for a form and for a CSV file. */

import { formatMoney } from '@/lib/format.js'

/**
 * @param {{ kind: string }} field
 * @param {any} value as saved
 * @param {Record<string, string>} names of contacts and members, by id
 * @param {string} currency
 */
export function shownValue(field, value, names, currency) {
  if (value === null || value === undefined || value === '') return ''
  if (field.kind === 'money') return formatMoney(value, currency)
  if (field.kind === 'yes_no') return value ? 'Yes' : 'No'
  if (field.kind === 'link_contact' || field.kind === 'link_member') return names[value] ?? ''
  return String(value)
}

/** What a saved value looks like in its form field. */
export function toForm(field, value) {
  if (value === null || value === undefined) return ''
  if (field.kind === 'money') return String(value / 100)
  if (field.kind === 'yes_no') return value ? 'yes' : 'no'
  return String(value)
}

/** What a form field is saved as; null empties it. */
export function fromForm(field, text) {
  const typed = String(text ?? '').trim()
  if (!typed) return null
  if (field.kind === 'money') return Math.round(Number(typed.replace(/,/g, '')) * 100)
  if (field.kind === 'number') return Number(typed.replace(/,/g, ''))
  if (field.kind === 'yes_no') return typed === 'yes'
  return typed
}

function cell(text) {
  // A spreadsheet would run a cell that starts like a formula
  const safe = /^[=+\-@\t\r]/.test(text) ? `'${text}` : text
  return /[",\n\r]/.test(safe) ? `"${safe.replace(/"/g, '""')}"` : safe
}

export function toCsv(fields, rows, names, currency) {
  const lines = [
    fields.map((field) => cell(field.label)),
    ...rows.map((row) => fields.map((f) => cell(shownValue(f, row.data[f.key], names, currency)))),
  ]
  return lines.map((line) => line.join(',')).join('\r\n')
}
