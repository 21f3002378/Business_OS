import { describe, expect, it } from 'vitest'

import { drawOffice } from '@/lib/drawOffice.js'
import { lookOf } from '@/lib/figures.js'
import {
  boundsOf,
  cardPlace,
  fitView,
  keepInside,
  layoutRooms,
  levelOf,
  newNotes,
  roomState,
  zoomAt,
} from '@/lib/office.js'

/** A company with this many departments, the first one the leadership, and people spread out. */
function company(rooms, people, spread = (n) => n % rooms) {
  const departments = Array.from({ length: rooms }, (_, index) => ({
    id: `d${index}`,
    key: index ? `dep${index}` : 'leadership',
    name: `Room ${index}`,
  }))
  const members = Array.from({ length: people }, (_, index) => ({
    id: `m${index}`,
    name: `Member ${index}`,
    kind: index ? 'ai' : 'human',
    reports_to_id: index ? 'm0' : null,
    departmentId: `d${spread(index)}`,
  }))
  return { departments, members }
}

const overlap = (a, b) =>
  a.x < b.x + b.w - 0.001 &&
  b.x < a.x + a.w - 0.001 &&
  a.y < b.y + b.d - 0.001 &&
  b.y < a.y + a.d - 0.001

describe('the plan of the office', () => {
  const SIZES = [1, 2, 3, 4, 5, 7, 9, 12].flatMap((rooms) =>
    [1, 3, 12, 40, 60].flatMap((people) => [
      [rooms, people, 'spread evenly', undefined],
      [rooms, people, 'all in one room', () => rooms - 1],
    ]),
  )

  it.each(SIZES)('seats %i rooms and %i people, %s', (rooms, people, _, spread) => {
    const { departments, members } = company(rooms, people, spread)

    const plan = layoutRooms(departments, members)

    expect(plan.rooms).toHaveLength(rooms)
    const desks = plan.rooms.flatMap((room) => room.desks.map((desk) => ({ ...desk, room })))
    expect(desks.map((desk) => desk.memberId).sort()).toEqual(members.map((m) => m.id).sort())
    for (const desk of desks) {
      expect(desk.x).toBeGreaterThan(desk.room.x + 1)
      expect(desk.x).toBeLessThan(desk.room.x + desk.room.w - 1)
      expect(desk.y).toBeGreaterThan(desk.room.y + 1)
      expect(desk.y).toBeLessThan(desk.room.y + desk.room.d - 1)
    }
    for (const [index, desk] of desks.entries()) {
      for (const other of desks.slice(index + 1)) {
        // Side by side or one behind the other, but never on top of each other
        const apart = Math.abs(desk.x - other.x) > 2.9 || Math.abs(desk.y - other.y) > 2.9
        expect(apart, `${desk.memberId} and ${other.memberId}`).toBe(true)
      }
    }
    for (const [index, room] of plan.rooms.entries()) {
      expect(room.x + room.w).toBeLessThanOrEqual(plan.width + 0.001)
      expect(room.y + room.d).toBeLessThanOrEqual(plan.depth + 0.001)
      for (const other of plan.rooms.slice(index + 1)) {
        expect(overlap(room, other), `${room.id} and ${other.id}`).toBe(false)
      }
    }
    expect(layoutRooms(departments, members)).toEqual(plan)
  })

  it('seats somebody without a department with the leadership', () => {
    const { departments, members } = company(3, 2)

    const plan = layoutRooms(departments, [...members, { id: 'x', departmentId: null }])

    const head = plan.rooms.find((room) => room.isHead)
    expect(head.id).toBe('d0')
    expect(head.desks.map((desk) => desk.memberId)).toContain('x')
  })

  it('writes every name as text, never as markup', () => {
    const { departments, members } = company(2, 2)
    departments[1].name = '<img src=x onerror=alert(1)>'
    members[1].name = '"><script>alert(1)</script>'
    const looks = Object.fromEntries(members.map((each, index) => [each.id, lookOf(each, index)]))
    const plan = layoutRooms(departments, members)

    const svg = drawOffice(plan, looks, '<b>Company</b>')

    expect(svg).not.toContain('<img')
    expect(svg).not.toContain('<script')
    expect(svg).not.toContain('<b>')
    expect(svg).toContain('&lt;img')
  })

  it('lets the most urgent person stand for the room', () => {
    expect(roomState(['free', 'working', 'needs_help'])).toBe('needs_help')
    expect(roomState(['free', 'waiting', 'working'])).toBe('working')
    expect(roomState(['free', 'no_job'])).toBe('free')
    expect(roomState([])).toBe('free')
  })
})

describe('looking at the office', () => {
  const frame = { w: 1200, h: 700 }
  const bounds = boundsOf({ width: 30, depth: 20 })

  it('shows all of it on the screen at first', () => {
    const view = fitView(bounds, frame)

    expect(view.x + bounds.x * view.k).toBeGreaterThanOrEqual(23.9)
    expect(view.x + (bounds.x + bounds.w) * view.k).toBeLessThanOrEqual(frame.w - 23.9)
    expect(view.y + bounds.y * view.k).toBeGreaterThanOrEqual(23.9)
    expect(view.y + (bounds.y + bounds.h) * view.k).toBeLessThanOrEqual(frame.h - 23.9)
  })

  it('keeps the point under the fingers where it is, within the limits', () => {
    const view = { k: 1, x: 10, y: 20 }
    const point = { x: 300, y: 200 }

    const near = zoomAt(view, point, 2, { min: 0.5, max: 4 })

    expect(near.k).toBe(2)
    expect((point.x - near.x) / near.k).toBeCloseTo((point.x - view.x) / view.k)
    expect((point.y - near.y) / near.k).toBeCloseTo((point.y - view.y) / view.k)
    expect(zoomAt(view, point, 100, { min: 0.5, max: 4 }).k).toBe(4)
    expect(zoomAt(view, point, 0.001, { min: 0.5, max: 4 }).k).toBe(0.5)
  })

  it('can be pushed around, but never off the screen', () => {
    for (const x of [-9000, 9000]) {
      const view = keepInside({ k: 1, x, y: x }, bounds, frame)

      expect(view.x + bounds.x + bounds.w).toBeGreaterThan(0)
      expect(view.x + bounds.x).toBeLessThan(frame.w)
      expect(view.y + bounds.y + bounds.h).toBeGreaterThan(0)
      expect(view.y + bounds.y).toBeLessThan(frame.h)
    }
  })

  it('says more about the desks the nearer one looks', () => {
    expect([10, 40, 100].map(levelOf)).toEqual(['far', 'near', 'desk'])
  })

  it.each([
    ['right', { x: 200, y: 300 }],
    ['left', { x: 1100, y: 300 }],
  ])('puts the small card to the %s of a desk', (side, desk) => {
    const card = { w: 300, h: 260 }

    const place = cardPlace(desk, card, frame)

    expect(place.side).toBe(side)
    expect(place.x).toBeGreaterThanOrEqual(0)
    expect(place.x + card.w).toBeLessThanOrEqual(frame.w)
    expect(place.y).toBeGreaterThanOrEqual(0)
    expect(place.y + card.h).toBeLessThanOrEqual(frame.h)
  })

  it('puts the small card where it hides the fewest colleagues', () => {
    const card = { w: 300, h: 260 }
    const desk = { x: 600, y: 350 }
    const toTheRight = [{ x: 750, y: 350 }, { x: 800, y: 300 }]

    expect(cardPlace(desk, card, frame, toTheRight).side).toBe('left')
    expect(cardPlace(desk, card, frame, []).side).toBe('right')
  })

  it('keeps the card on a small screen', () => {
    const card = { w: 330, h: 260 }
    const small = { w: 360, h: 640 }
    for (const desk of [{ x: 10, y: 10 }, { x: 350, y: 630 }, { x: 180, y: 320 }]) {
      const place = cardPlace(desk, card, small)

      expect(place.x).toBeGreaterThanOrEqual(0)
      expect(place.x + card.w).toBeLessThanOrEqual(small.w)
      expect(place.y).toBeGreaterThanOrEqual(0)
      expect(place.y + card.h).toBeLessThanOrEqual(small.h)
    }
  })

  it('lets a note fly once for each new hand-over', () => {
    const asked = { task_id: 't1', what: 'asked' }
    const answered = { task_id: 't1', what: 'answered' }

    const first = newNotes([asked], null)
    const second = newNotes([asked, answered], first.seen)

    expect(first.notes).toEqual([])
    expect(second.notes).toEqual([answered])
    expect(newNotes([asked, answered], second.seen).notes).toEqual([])
  })
})
