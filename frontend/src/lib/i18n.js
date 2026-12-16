/**
 * The words of the daily pages in English and Hindi (S20-02). No library: two JSON files and a
 * small function. A key without a Hindi text falls back to English (a test lists them).
 * Sentences that come from the server stay in the language they were written in.
 */

import en from '@/i18n/en.json'
import hi from '@/i18n/hi.json'
import { useSessionStore } from '@/stores/session.js'

export const TEXTS = { en, hi }
export const LANGUAGES = ['en', 'hi']

/**
 * @param {string | null | undefined} language
 * @param {string} key
 * @param {Record<string, string | number>} [values] put in place of {name}
 */
export function translate(language, key, values = {}) {
  const text = TEXTS[language]?.[key] ?? TEXTS.en[key] ?? key
  return text.replace(/\{(\w+)\}/g, (found, name) => String(values[name] ?? found))
}

/** The words of the login on screen. Reactive: the page changes when the language does. */
export function t(key, values = {}) {
  let language = 'en'
  try {
    language = useSessionStore().user?.language ?? 'en'
  } catch {
    // no store yet (a part shown alone): English
  }
  return translate(language, key, values)
}
