import { describe, expect, it } from 'vitest'

import { drawOffice } from '@/lib/drawOffice.js'
import { layoutRooms } from '@/lib/office.js'

const plan = layoutRooms(
  [
    { id: 'a', key: 'sales', name: 'Sales' },
    { id: 'b', key: 'production', name: 'Production' },
  ],
  [],
)
// The flame and the wax of a candle are drawn with colours that nothing else uses
const CANDLE = '#e8a48f'

describe('the goods on the counters', () => {
  it('draws candles only for a candle business', () => {
    const withCandles = drawOffice(plan, {}, 'Glow', 'candles')
    const boxes = drawOffice(plan, {}, 'Glow', 'boxes')
    const screens = drawOffice(plan, {}, 'Glow', 'screens')
    expect(withCandles).not.toBe(boxes)
    expect(boxes).not.toBe(screens)
    const count = (svg) => svg.split(CANDLE).length
    expect(count(boxes)).toBeLessThan(count(withCandles))
    expect(count(screens)).toBeLessThan(count(withCandles))
  })

  it('draws boxes when nothing is said', () => {
    expect(drawOffice(plan, {}, 'Glow')).toBe(drawOffice(plan, {}, 'Glow', 'boxes'))
  })
})
