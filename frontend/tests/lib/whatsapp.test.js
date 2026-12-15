import { describe, expect, it } from 'vitest'

import { whatsappLink, whatsappNumber } from '@/lib/whatsapp.js'

describe('whatsappNumber', () => {
  it('keeps only digits, drops a leading 0 and gives ten digits the code of India', () => {
    expect(whatsappNumber('98765 43210')).toBe('919876543210')
    expect(whatsappNumber('098765-43210')).toBe('919876543210')
    expect(whatsappNumber('+91 98765 43210')).toBe('919876543210')
    expect(whatsappNumber('+44 7700 900123')).toBe('447700900123')
  })

  it('is null when it is not clear', () => {
    for (const bad of ['', null, undefined, 'call me', '12345', '9876']) {
      expect(whatsappNumber(bad)).toBeNull()
    }
  })
})

describe('whatsappLink', () => {
  it('fills in the text, safely', () => {
    expect(whatsappLink('9876543210', 'Hello & thanks ₹5')).toBe(
      'https://wa.me/919876543210?text=Hello%20%26%20thanks%20%E2%82%B95',
    )
    expect(whatsappLink('nope', 'x')).toBeNull()
  })
})
