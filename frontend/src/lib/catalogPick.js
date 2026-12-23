/**
 * Picking from the catalog and putting it on a room (S45-10, D269), one way for all: a mouse
 * drags an item onto a room sign; the keyboard and a phone press the item, then press a room.
 * Either way the card of the item opens; nothing is added before its own button is pressed.
 * Pure: the office keeps the state, these functions say what it becomes.
 */

/** The width below which the office is a phone's (the same as the office's own). */
export const PHONE = '(max-width: 47.99rem)'

/** The kind of data a catalog item carries while it is dragged. */
export const DRAG_TYPE = 'application/x-businessos-catalog'

/**
 * @typedef {object} Item
 * @property {'team' | 'post'} kind
 * @property {string} key
 * @property {string} title
 */

/**
 * Where an item was put: a room (a department) or the floor ("a room of its own").
 * @typedef {{ kind: 'room', id: string, name: string } | { kind: 'floor' }} Target
 */

/** @typedef {{ item: Item | null }} PickState */

/** Nothing is picked. @type {PickState} */
export const NOTHING = Object.freeze({ item: null })

/** @returns {boolean} the screen is a phone's */
export const onPhone = () => Boolean(window.matchMedia?.(PHONE).matches)

/**
 * Press an item: it is picked; pressing the picked one again puts it back.
 * @param {PickState} state
 * @param {Item} item
 * @returns {PickState}
 */
export function pick(state, item) {
  if (state.item && same(state.item, item)) return NOTHING
  return { item: { kind: item.kind, key: item.key, title: item.title } }
}

/** Esc, or the card was opened. @returns {PickState} */
export const unpick = () => NOTHING

/** @param {PickState} state */
export const isPicking = (state) => Boolean(state.item)

/**
 * A room (or the floor) was pressed or an item dropped on it.
 * @param {PickState} state
 * @param {Target} target
 * @param {Item | null} [dropped] what a drag carried; else the picked item
 * @returns {{ state: PickState, card: { item: Item, target: Target } | null }} the card to open,
 *   or none: then the press was an ordinary press of the room
 */
export function dropOn(state, target, dropped = null) {
  const item = dropped ?? state.item
  if (!item) return { state, card: null }
  return { state: NOTHING, card: { item, target } }
}

/**
 * What the office says while an item is picked.
 * @param {PickState} state
 */
export const hintOf = (state) =>
  state.item ? `Now choose a room for ${state.item.title}. Press Esc to stop.` : ''

/** @param {Item} a @param {Item} b */
const same = (a, b) => a.kind === b.kind && a.key === b.key

/**
 * Put an item on a drag.
 * @param {DataTransfer} transfer
 * @param {Item} item
 */
export function startDrag(transfer, item) {
  transfer.setData(DRAG_TYPE, JSON.stringify({ kind: item.kind, key: item.key, title: item.title }))
  transfer.effectAllowed = 'copy'
}

/** @param {DataTransfer | null | undefined} transfer @returns {boolean} a catalog item comes */
export const carriesItem = (transfer) => Boolean(transfer && [...transfer.types].includes(DRAG_TYPE))

/**
 * The item a drop brought, or null for anything else (a file, a text).
 * @param {DataTransfer | null | undefined} transfer
 * @returns {Item | null}
 */
export function itemOfDrop(transfer) {
  if (!carriesItem(transfer)) return null
  try {
    const item = JSON.parse(transfer.getData(DRAG_TYPE))
    const fine =
      (item?.kind === 'team' || item?.kind === 'post') &&
      typeof item.key === 'string' &&
      typeof item.title === 'string'
    return fine ? { kind: item.kind, key: item.key, title: item.title } : null
  } catch {
    return null
  }
}
