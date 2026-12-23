import { describe, expect, it } from 'vitest'

import {
  byDay,
  dayLabel,
  inDayOrder,
  mondayOf,
  monthLabel,
  weekdayNames,
  weeksOf,
} from '@/lib/social.js'
import { nextMonth, onCalendar, planInUse } from '@/stores/social.js'

describe('the days of the Posts page', () => {
  it('lays a month out in weeks from Monday', () => {
    // 1 January 2027 is a Friday
    const weeks = weeksOf('2027-01')
    expect(weeks[0]).toEqual([null, null, null, null, '2027-01-01', '2027-01-02', '2027-01-03'])
    expect(weeks.at(-1)).toEqual([
      '2027-01-25',
      '2027-01-26',
      '2027-01-27',
      '2027-01-28',
      '2027-01-29',
      '2027-01-30',
      '2027-01-31',
    ])
    expect(weeks.flat().filter(Boolean)).toHaveLength(31)
    expect(weeksOf('2027-02').flat().filter(Boolean)).toHaveLength(28)
  })

  it('names months and days without shifting the day', () => {
    expect(monthLabel('2027-01')).toBe('January 2027')
    expect(dayLabel('2027-01-12')).toContain('12 Jan')
    expect(dayLabel('2027-01-12')).toContain('Tue')
    expect(weekdayNames()[0]).toBe('Mon')
    expect(monthLabel('2027-01', 'hi')).toContain('2027')
  })

  it('counts the next month over the year', () => {
    expect(nextMonth('2026-12')).toBe('2027-01')
    expect(nextMonth('2027-01')).toBe('2027-02')
  })

  it('sorts and groups posts by day', () => {
    const posts = [
      { id: 'b', day: '2027-01-12', at: '19:00' },
      { id: 'a', day: '2027-01-05', at: '10:00' },
      { id: 'c', day: '2027-01-12', at: '09:00' },
    ]
    expect(inDayOrder(posts).map((post) => post.id)).toEqual(['a', 'c', 'b'])
    expect(Object.keys(byDay(posts))).toEqual(['2027-01-12', '2027-01-05'])
  })

  it('uses the accepted plan, else the proposal, and leaves skipped posts off', () => {
    const accepted = { id: 'p1', state: 'accepted' }
    const proposed = { id: 'p2', state: 'proposed' }
    expect(planInUse([proposed, accepted])).toBe(accepted)
    expect(planInUse([proposed, { id: 'p0', state: 'outdated' }])).toBe(proposed)
    expect(planInUse([])).toBeNull()
    expect(onCalendar({ state: 'skipped' })).toBe(false)
    expect(onCalendar({ state: 'planned' })).toBe(true)
  })

  it("finds the Monday of a day's week, and the next one", () => {
    expect(mondayOf(new Date(2027, 0, 13, 10))).toBe('2027-01-11')
    expect(mondayOf(new Date(2027, 0, 11, 0, 5))).toBe('2027-01-11')
    expect(mondayOf(new Date(2027, 0, 17, 23))).toBe('2027-01-11')
    expect(mondayOf(new Date(2026, 11, 30), 1)).toBe('2027-01-04')
  })
})
