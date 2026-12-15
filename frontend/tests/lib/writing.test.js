import { describe, expect, it } from 'vitest'

import { thingsToSave, toPaise } from '@/lib/writing.js'

describe('toPaise', () => {
  it('cuts rupees into paise without a float', () => {
    expect(toPaise('1,500')).toBe(150000)
    expect(toPaise('₹ 450.5')).toBe(45050)
    expect(toPaise('0.07')).toBe(7)
    expect(toPaise('19.99')).toBe(1999)
    expect(toPaise(12)).toBe(1200)
  })

  it('is null for what is no amount', () => {
    for (const bad of ['', 'a lot', '0', '-5', '1.234', '1e5', null, undefined]) {
      expect(toPaise(bad)).toBeNull()
    }
  })
})

describe('thingsToSave', () => {
  it('sends the words that were seen with each thing', () => {
    const card = {
      things: [
        { kind: 'spent', data: { amount_minor: 100 }, sentence: 'You spent ₹1 on tea today.' },
      ],
    }
    expect(thingsToSave(card, { 0: { 'item:wax': 'new' } })).toEqual([
      {
        kind: 'spent',
        data: { amount_minor: 100 },
        answers: { 'item:wax': 'new' },
        seen: 'You spent ₹1 on tea today.',
      },
    ])
  })
})
