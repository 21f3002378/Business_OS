/** What everybody does now, in the owner's words. */

import { formatMoment } from '@/lib/format.js'

/**
 * @typedef {import('@/api/live.js').MemberNow} MemberNow
 * @typedef {import('@/api/live.js').Handover} Handover
 */

/** @param {string[]} names */
function listOf(names) {
  if (names.length < 2) return names.join('')
  return `${names.slice(0, -1).join(', ')} and ${names.at(-1)}`
}

const TEXT = {
  working: ({ title }) => `Working: ${title}`,
  needs_help: ({ title }) => `Needs help: ${title}`,
  waits_for_you: ({ title }) => `Waits for you: ${title}`,
  waits_for_owner: ({ title }) => `Waits for the owner: ${title}`,
  waiting: ({ title }) => `Tries again later: ${title}`,
  comes_next: ({ title }) => `Comes next: ${title}`,
  free: () => 'Free',
  paused: () => 'Paused',
  no_job: () => 'No work yet',
}

/** One or two words, so that a state is never told by colour alone. */
const WORD = {
  working: 'Works',
  with_colleagues: 'Waits for a colleague',
  waits_for_you: 'Needs you',
  waits_for_owner: 'Waits for the owner',
  needs_help: 'Needs help',
  waiting: 'Tries again later',
  comes_next: 'Comes next',
  free: 'Free',
  paused: 'Paused',
  no_job: 'No work yet',
}

/** @param {string | undefined} state */
export const stateWord = (state) => WORD[state] ?? ''

/**
 * The few words above a desk. A free desk says when its next work comes (decision D98).
 * @param {MemberNow | undefined} now
 * @param {(memberId: string) => string} nameOf
 * @returns {string}
 */
export function deskWords(now, nameOf) {
  if (!now) return ''
  if (now.state === 'free') {
    return now.next?.starts_at ? `Next ${formatMoment(now.next.starts_at)}` : ''
  }
  if (now.state === 'with_colleagues') {
    return now.waits_for_ids.length ? `Waits for ${listOf(now.waits_for_ids.map(nameOf))}` : ''
  }
  if (now.state === 'working') return now.title ?? ''
  return stateWord(now.state)
}

/**
 * One line for the card of an employee.
 * @param {MemberNow} now
 * @param {(memberId: string) => string} nameOf
 * @returns {string}
 */
export function nowSentence(now, nameOf) {
  if (now.state !== 'with_colleagues') return TEXT[now.state](now)
  return now.waits_for_ids.length
    ? `Waits for ${listOf(now.waits_for_ids.map(nameOf))}: ${now.title}`
    : `Waits for colleagues: ${now.title}`
}

/**
 * Who was asked by whom, one entry per pair: two arrows between the same two would lie on top
 * of each other.
 * @param {Handover[]} handovers
 * @returns {(Handover & { more: number })[]}
 */
export function pairsOf(handovers) {
  /** @type {Map<string, Handover & { more: number }>} */
  const pairs = new Map()
  for (const handover of handovers) {
    const key = `${handover.from_id}>${handover.to_id}`
    const known = pairs.get(key)
    if (known) known.more += 1
    else pairs.set(key, { ...handover, more: 0 })
  }
  return [...pairs.values()]
}

/**
 * How long to wait before asking again without a stream.
 * @param {import('@/api/live.js').Live | null} live
 * @returns {number} milliseconds
 */
export function livePollDelay(live) {
  const busy = live?.members.some(({ state }) => !['free', 'paused', 'no_job', 'waits_for_you', 'waits_for_owner'].includes(state))
  return busy ? 3_000 : 30_000
}
