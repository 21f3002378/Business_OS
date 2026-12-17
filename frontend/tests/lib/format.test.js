import { describe, expect, it } from 'vitest'

import {
  formatChange,
  formatCount,
  formatDay,
  formatDays,
  formatMoney,
  formatQuantity,
} from '@/lib/format.js'

describe('formatMoney', () => {
  it.each([
    [12345650, '₹1,23,456.50'],
    [12345600, '₹1,23,456'],
    [123456789, '₹12,34,567.89'],
    [1000000000, '₹1,00,00,000'],
    [99900, '₹999'],
    [5, '₹0.05'],
    [0, '₹0'],
    [-2097000, '−₹20,970'],
  ])('shows %i paise as %s', (amount, text) => {
    expect(formatMoney(amount)).toBe(text)
  })

  it('uses the currency of the company', () => {
    expect(formatMoney(150050, 'USD')).toBe('$1,500.50')
  })
})

describe('quantities', () => {
  it.each([
    ['18.25', 'kg', '18.25 kg'],
    ['123456', 'pcs', '1,23,456 pcs'],
    ['0', 'pcs', '0 pcs'],
    ['-0.18', 'kg', '−0.18 kg'],
    // More digits than a JavaScript number can hold
    ['12345678901234567.123456', 'g', '12,34,56,78,90,12,34,567.123456 g'],
  ])('shows %s %s as %s', (quantity, unit, text) => {
    expect(formatQuantity(quantity, unit)).toBe(text)
  })

  it('marks what came in and what went out', () => {
    expect(formatChange('12', 'pcs')).toBe('+12 pcs')
    expect(formatChange('-0.5', 'kg')).toBe('−0.5 kg')
  })
})

describe('days', () => {
  it('shows a calendar day without shifting it', () => {
    expect(formatDay('2026-12-13')).toBe('13 Dec 2026')
    expect(formatDay('2026-01-01')).toBe('1 Jan 2026')
  })

  it('counts days and things', () => {
    expect(formatDays(1)).toBe('1 day')
    expect(formatDays(0)).toBe('0 days')
    expect(formatDays(9)).toBe('9 days')
    expect(formatCount(12345)).toBe('12,345')
  })
})

describe('daysLateNow and plural (S29-12, S29-13)', () => {
  it('counts the days late from today, not from the day a text was written', async () => {
    const { daysLateNow } = await import('@/lib/format.js')
    const now = new Date(2026, 11, 17, 23, 30)
    // sold 3 Dec, 14 days agreed: 14 days after the sale is 17 Dec, so it is not late yet
    expect(daysLateNow('2026-12-03', 14, now)).toBe(0)
    expect(daysLateNow('2026-12-02', 14, now)).toBe(1)
    expect(daysLateNow('2026-11-02', 15, now)).toBe(30)
  })

  it('puts the noun in the right number', async () => {
    const { plural } = await import('@/lib/format.js')
    expect(plural(1, 'AI call')).toBe('1 AI call')
    expect(plural(2, 'AI call')).toBe('2 AI calls')
    expect(plural(0, 'credit')).toBe('0 credits')
  })
})
