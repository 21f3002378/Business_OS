import { describe, expect, it } from 'vitest'

import { TEXTS, translate } from '@/lib/i18n.js'

describe('the words of the pages', () => {
  it('has a Hindi text for every English one', () => {
    const missing = Object.keys(TEXTS.en).filter((key) => !(key in TEXTS.hi))
    expect(missing).toEqual([])
  })

  it('has no Hindi text without an English one, and the same {places} in both', () => {
    const extra = Object.keys(TEXTS.hi).filter((key) => !(key in TEXTS.en))
    expect(extra).toEqual([])
    const places = (text) => (text.match(/\{\w+\}/g) ?? []).sort()
    for (const key of Object.keys(TEXTS.en)) {
      expect(places(TEXTS.hi[key]), key).toEqual(places(TEXTS.en[key]))
    }
  })

  it('puts the values in place and falls back to English, then to the key', () => {
    expect(translate('hi', 'work.by', { day: '5 Jan' })).toBe('5 Jan तक')
    expect(translate('fr', 'work.late')).toBe('Late')
    expect(translate('hi', 'no.such.key')).toBe('no.such.key')
  })

  it('writes no English word in a Hindi text, except names that stay', () => {
    const allowed = new Set(['CEO', 'AI', 'English'])
    for (const [key, text] of Object.entries(TEXTS.hi)) {
      const english = (text.replace(/\{\w+\}/g, '').match(/[A-Za-z]{2,}/g) ?? []).filter(
        (word) => !allowed.has(word),
      )
      expect(english, key).toEqual([])
    }
  })
})
