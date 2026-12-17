/**
 * The fixed words of the pages in Hindi (sprint 24, D148).
 *
 * `i18n/pages.hi.json` maps an English text of a page to the Hindi one; `{}` stands for a part
 * that changes (a name, a number, a date), `{1}`, `{2}` in the Hindi when the order differs. The
 * page is translated as it is shown: a text that is not in the file stays as it is, so names,
 * records and what people wrote are not touched. Switching back to English puts every text back.
 */

import words from '@/i18n/pages.hi.json'

const ATTRIBUTES = ['placeholder', 'aria-label', 'title']
// What a person typed or said is theirs
const OWN_WORDS = 'script, style, textarea, [contenteditable="true"], [data-own-words]'

const exact = new Map()
const patterns = []

const escaped = (text) => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

for (const [english, hindi] of Object.entries(words)) {
  if (!english.includes('{}')) {
    exact.set(english, hindi)
    continue
  }
  const fixed = english.split('{}')
  const letters = fixed.join('').replace(/[^A-Za-z]/g, '').length
  // "{} to {}" would match almost any sentence
  if (letters < 4) continue
  patterns.push({
    letters,
    find: new RegExp(`^${fixed.map(escaped).join('(.*?)')}$`),
    hindi,
  })
}
// The pattern that says most comes first
patterns.sort((a, b) => b.letters - a.letters)

const MONTHS = {
  Jan: 'जनवरी',
  Feb: 'फ़रवरी',
  Mar: 'मार्च',
  Apr: 'अप्रैल',
  May: 'मई',
  Jun: 'जून',
  Jul: 'जुलाई',
  Aug: 'अगस्त',
  Sep: 'सितंबर',
  Oct: 'अक्तूबर',
  Nov: 'नवंबर',
  Dec: 'दिसंबर',
}
const DATE = new RegExp(`\\b(\\d{1,2}) (${Object.keys(MONTHS).join('|')})\\b`, 'g')
const TIME = /\b(?:at )?(\d{1,2}):(\d{2}) ?(am|pm)\b/gi

/** "सुबह", "दोपहर", "शाम" or "रात" for a time on the 12-hour clock. */
function partOfDay(hour, pm) {
  const h24 = (hour % 12) + (pm ? 12 : 0)
  if (h24 < 4) return 'रात'
  if (h24 < 12) return 'सुबह'
  if (h24 < 16) return 'दोपहर'
  if (h24 < 19) return 'शाम'
  return 'रात'
}

// A job title in brackets after a name: "Rohan (Finance Manager)"
const TITLE_IN_BRACKETS = /\(([A-Z][A-Za-z ]+)\)/g

/** Dates and times that a page writes in English: "10 Dec 2026", "at 9:10 am". */
function datesAndTimes(text) {
  return text
    .replace(TITLE_IN_BRACKETS, (whole, title) => {
      const hindi = exact.get(title)
      return hindi ? `(${hindi})` : whole
    })
    .replace(DATE, (_, day, month) => `${day} ${MONTHS[month]}`)
    .replace(
      TIME,
      (_, hour, minute, ampm) =>
        `${partOfDay(Number(hour), ampm.toLowerCase() === 'pm')} ${hour}:${minute} बजे`,
    )
}

const HINDI_MONTHS = Object.values(MONTHS).join('|')
const RANGE = new RegExp(`(${HINDI_MONTHS})( \\d{4})? to (\\d)`, 'g')

/** What the file says for a text, without the spaces around it. null: it says nothing. */
function lookup(plain, depth) {
  let found = exact.get(plain) ?? null
  if (found !== null) return found
  for (const { find, hindi, letters } of patterns) {
    const match = find.exec(plain)
    if (!match) continue
    // A short pattern such as "{} more" is for a number or a name, not for a whole sentence
    if (letters < 10 && match.slice(1).some((part) => part.length > 40)) continue
    const parts = match
      .slice(1)
      .map((part) => (depth > 0 ? inHindi(part, depth - 1) : null) ?? part)
    let next = 0
    found = hindi.replace(/\{(\d?)\}/g, (_, number) => parts[number ? number - 1 : next++] ?? '')
    break
  }
  return found
}

/**
 * @param {string} text
 * @param {number} [depth] how often a part that changes may be looked up itself
 * @returns {string | null} the Hindi text, or null if there is none
 */
export function inHindi(text, depth = 1) {
  const plain = text.replace(/\s+/g, ' ').trim()
  if (!plain || !/[A-Za-z]/.test(plain)) return null
  const found = lookup(plain, depth)
  // Dates and times are written in Hindi also where the file knows the rest, or none of it
  const written = datesAndTimes(found ?? plain).replace(RANGE, '$1$2 से $3')
  if (found === null && written === plain) return null
  const before = text.match(/^\s*/)[0]
  const after = text.match(/\s*$/)[0]
  return `${before}${written}${after}`
}

/** What was shown in English, for each text node and attribute that was changed. */
const changed = new Map()

function remember(node, key, english, hindi) {
  const entry = changed.get(node) ?? {}
  entry[key] = { english, hindi }
  changed.set(node, entry)
}

function translateText(node) {
  if (node.parentElement?.closest(OWN_WORDS)) return
  const hindi = inHindi(node.nodeValue)
  if (hindi === null || hindi === node.nodeValue) return
  remember(node, '#text', node.nodeValue, hindi)
  node.nodeValue = hindi
}

function translateAttributes(element) {
  if (element.closest('[data-own-words]')) return
  for (const name of ATTRIBUTES) {
    const value = element.getAttribute(name)
    const hindi = value ? inHindi(value) : null
    if (hindi === null || hindi === value) continue
    remember(element, name, value, hindi)
    element.setAttribute(name, hindi)
  }
}

function translateTree(root) {
  if (root.nodeType === Node.TEXT_NODE) return translateText(root)
  if (root.nodeType !== Node.ELEMENT_NODE) return
  translateAttributes(root)
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT)
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (node.nodeType === Node.TEXT_NODE) translateText(node)
    else translateAttributes(node)
  }
}

function putBack() {
  for (const [node, entry] of changed) {
    for (const [key, { english, hindi }] of Object.entries(entry)) {
      if (key === '#text') {
        if (node.nodeValue === hindi) node.nodeValue = english
      } else if (node.getAttribute(key) === hindi) node.setAttribute(key, english)
    }
  }
  changed.clear()
}

let observer = null

/**
 * Show the fixed words under `root` in Hindi, also those that appear later, or in English again.
 * @param {HTMLElement} root
 * @param {boolean} hindi
 */
export function showPagesIn(root, hindi) {
  observer?.disconnect()
  observer = null
  if (!hindi) return putBack()
  translateTree(root)
  observer = new MutationObserver((records) => {
    for (const record of records) {
      if (record.type === 'childList') record.addedNodes.forEach(translateTree)
      else if (record.type === 'characterData') translateText(record.target)
      else translateAttributes(record.target)
    }
    for (const node of changed.keys()) if (!node.isConnected) changed.delete(node)
  })
  observer.observe(root, {
    subtree: true,
    childList: true,
    characterData: true,
    attributes: true,
    attributeFilter: ATTRIBUTES,
  })
}
