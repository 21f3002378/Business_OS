/** Days and months of the Posts page (S46-11). Every day comes from the server; this shows it. */

const locale = (language) => (language === 'hi' ? 'hi-IN' : 'en-IN')

/** A calendar day "2027-01-12" as a date at midnight UTC, so it never shifts. */
const utc = (day) => new Date(`${day}T00:00:00Z`)

/**
 * "2027-01" as "January 2027" (or in Hindi).
 * @param {string} month
 * @param {string} [language]
 */
export function monthLabel(month, language = 'en') {
  return new Intl.DateTimeFormat(locale(language), {
    month: 'long',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(utc(`${month}-01`))
}

/**
 * "2027-01-12" as "Tue, 12 Jan".
 * @param {string} day
 * @param {string} [language]
 */
export function dayLabel(day, language = 'en') {
  return new Intl.DateTimeFormat(locale(language), {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    timeZone: 'UTC',
  }).format(utc(day))
}

/**
 * The short names of the week's days, Monday first.
 * @param {string} [language]
 */
export function weekdayNames(language = 'en') {
  const format = new Intl.DateTimeFormat(locale(language), { weekday: 'short', timeZone: 'UTC' })
  // 2024-01-01 was a Monday
  return Array.from({ length: 7 }, (_, at) => format.format(utc(`2024-01-0${at + 1}`)))
}

const iso = (date) => date.toISOString().slice(0, 10)

/**
 * The weeks of a month, Monday first: each a list of 7 days, null outside the month.
 * @param {string} month "2027-01"
 * @returns {(string | null)[][]}
 */
export function weeksOf(month) {
  const first = utc(`${month}-01`)
  const days = new Date(Date.UTC(first.getUTCFullYear(), first.getUTCMonth() + 1, 0)).getUTCDate()
  const before = (first.getUTCDay() + 6) % 7
  const cells = Array.from({ length: before }, () => null)
  for (let number = 1; number <= days; number += 1) {
    cells.push(iso(new Date(Date.UTC(first.getUTCFullYear(), first.getUTCMonth(), number))))
  }
  while (cells.length % 7) cells.push(null)
  const weeks = []
  for (let at = 0; at < cells.length; at += 7) weeks.push(cells.slice(at, at + 7))
  return weeks
}

/**
 * The posts by day, each day in the order of the server.
 * @template {{ day: string }} T
 * @param {T[]} posts
 * @returns {Record<string, T[]>}
 */
export function byDay(posts) {
  const found = {}
  for (const post of posts) (found[post.day] ??= []).push(post)
  return found
}

/** Posts in date order, then by time; the server's order where both are the same. */
export const inDayOrder = (posts) =>
  [...posts].sort((a, b) => a.day.localeCompare(b.day) || (a.at ?? '').localeCompare(b.at ?? ''))

/**
 * The Monday of the week of a day, on the user's own clock, as "2027-01-11".
 * @param {Date} [now]
 * @param {number} [weeksLater] 1: the Monday after
 */
export function mondayOf(now = new Date(), weeksLater = 0) {
  const back = (now.getDay() + 6) % 7
  const monday = new Date(now.getFullYear(), now.getMonth(), now.getDate() - back + 7 * weeksLater)
  const two = (number) => String(number).padStart(2, '0')
  return `${monday.getFullYear()}-${two(monday.getMonth() + 1)}-${two(monday.getDate())}`
}
