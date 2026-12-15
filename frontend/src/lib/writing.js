/** Small helpers for writing down what happened. */

/**
 * Rupees as typed ("1,500", "450.50") in whole paise, or null when it is no amount. Never a
 * float: the digits are cut, not multiplied.
 * @param {string | number | null | undefined} text
 * @returns {number | null}
 */
export function toPaise(text) {
  const clean = String(text ?? '')
    .replace(/[,₹\s]/g, '')
    .trim()
  const found = /^(\d{1,11})(?:\.(\d{1,2}))?$/.exec(clean)
  if (!found) return null
  const paise = Number(found[1]) * 100 + Number((found[2] ?? '').padEnd(2, '0'))
  return paise > 0 ? paise : null
}

/**
 * What the page sends for saving: the things of a card, with the words that were seen.
 * @param {{ things: import('@/api/writing.js').Card[] }} card
 * @param {Record<string, Record<string, string>>} [answers] by thing position
 * @returns {import('@/api/writing.js').Thing[]}
 */
export function thingsToSave(card, answers = {}) {
  return card.things.map((thing, at) => ({
    kind: thing.kind,
    data: thing.data,
    answers: answers[at] ?? {},
    seen: thing.sentence,
  }))
}
