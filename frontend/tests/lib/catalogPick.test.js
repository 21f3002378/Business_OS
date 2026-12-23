/** S45-10: picking from the catalog, one way for the mouse, the keyboard and a phone. */
import { describe, expect, it } from 'vitest'

import {
  carriesItem,
  DRAG_TYPE,
  dropOn,
  hintOf,
  isPicking,
  itemOfDrop,
  NOTHING,
  pick,
  startDrag,
  unpick,
} from '@/lib/catalogPick.js'

const SUPPORT = { kind: 'team', key: 'support', title: 'Support team' }
const TARA = { kind: 'post', key: 'analyst', title: 'Analyst' }
const ROOM = { kind: 'room', id: 'd-sales', name: 'Sales' }

/** A drag's data, as a browser keeps it. */
function transfer(data = {}) {
  const kept = { ...data }
  return {
    get types() {
      return Object.keys(kept)
    },
    setData: (type, value) => (kept[type] = value),
    getData: (type) => kept[type] ?? '',
    effectAllowed: 'none',
  }
}

describe('pressing an item', () => {
  it('picks it and says what to do next', () => {
    const state = pick(NOTHING, SUPPORT)
    expect(isPicking(state)).toBe(true)
    expect(state.item).toEqual(SUPPORT)
    expect(hintOf(state)).toBe('Now choose a room for Support team. Press Esc to stop.')
  })

  it('puts it back when the picked item is pressed again, and picks another instead', () => {
    const state = pick(NOTHING, SUPPORT)
    expect(pick(state, SUPPORT)).toBe(NOTHING)
    expect(pick(state, TARA).item).toEqual(TARA)
  })

  it('ends with Esc, and then says nothing', () => {
    const state = unpick(pick(NOTHING, SUPPORT))
    expect(isPicking(state)).toBe(false)
    expect(hintOf(state)).toBe('')
  })
})

describe('pressing a room', () => {
  it('opens the card of the picked item for that room, and the pick ends', () => {
    const { state, card } = dropOn(pick(NOTHING, SUPPORT), ROOM)
    expect(card).toEqual({ item: SUPPORT, target: ROOM })
    expect(isPicking(state)).toBe(false)
  })

  it('is an ordinary press when nothing is picked', () => {
    const { state, card } = dropOn(NOTHING, ROOM)
    expect(card).toBeNull()
    expect(state).toBe(NOTHING)
  })

  it('takes what a drag brought, also onto the floor', () => {
    const { card } = dropOn(NOTHING, { kind: 'floor' }, TARA)
    expect(card).toEqual({ item: TARA, target: { kind: 'floor' } })
  })
})

describe('dragging', () => {
  it('carries the item and reads it back at the drop', () => {
    const drag = transfer()
    startDrag(drag, SUPPORT)
    expect(drag.effectAllowed).toBe('copy')
    expect(carriesItem(drag)).toBe(true)
    expect(itemOfDrop(drag)).toEqual(SUPPORT)
  })

  it('leaves a file, a text or a broken item alone', () => {
    expect(carriesItem(transfer({ Files: '' }))).toBe(false)
    expect(itemOfDrop(transfer({ 'text/plain': 'hello' }))).toBeNull()
    expect(itemOfDrop(transfer({ [DRAG_TYPE]: '{not json' }))).toBeNull()
    expect(itemOfDrop(transfer({ [DRAG_TYPE]: '{"kind":"room","key":"x","title":"X"}' }))).toBeNull()
    expect(itemOfDrop(null)).toBeNull()
  })
})
