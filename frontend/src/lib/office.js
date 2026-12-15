/**
 * The plan of the office and the arithmetic of looking at it. Pure functions: the same input
 * always gives the same office (sprint 9, draft A).
 *
 * One unit is about one metre. x goes along a row of rooms, y from the back to the front.
 */

/** The floor that one desk needs. */
const PLACE = { w: 3.3, d: 3 }
/** Free floor in front of the back wall, for shelves and cupboards. */
const BACK = 2.5
const SMALLEST = { w: 6.8, d: 6 }

/**
 * Rooms around the leadership. The order of the departments decides who stands where.
 * @param {{ id: string, key: string, name: string }[]} departments
 * @param {{ id: string, departmentId: string }[]} members
 */
export function layoutRooms(departments, members, headKey = 'leadership') {
  const head = departments.find((each) => each.key === headKey) ?? departments[0]
  const known = new Set(departments.map((each) => each.id))
  const rooms = departments.map((department) => ({
    ...department,
    isHead: department === head,
    // Who has no department stands with the leadership, so nobody is missing
    people: members.filter((member) =>
      known.has(member.departmentId)
        ? member.departmentId === department.id
        : department === head,
    ),
  }))
  const rows = rowsOf(
    rooms.find((room) => room.isHead),
    rooms.filter((room) => !room.isHead),
  ).map((row) => ({ rooms: row, sizes: row.map((room) => sizeFor(room.people.length)) }))
  const width = Math.max(...rows.map((row) => sum(row.sizes.map((size) => size.w))))

  let y = 0
  const placed = []
  for (const row of rows) {
    const depth = Math.max(...row.sizes.map((size) => size.d))
    const stretch = width / sum(row.sizes.map((size) => size.w))
    let x = 0
    row.rooms.forEach((room, index) => {
      const w = row.sizes[index].w * stretch
      placed.push({ ...room, x, y, w, d: depth, desks: desksIn(room.people, x, y, w, depth) })
      x += w
    })
    y += depth
  }
  return { width, depth: y, rooms: placed }
}

function rowsOf(head, others) {
  if (others.length <= 2) return [[others[0], head, others[1]].filter(Boolean)]
  const beside = others.length === 3 ? 0 : 2
  const rest = others.length - beside
  const front = others.length > 6 ? Math.floor(rest / 2) : 0
  const back = rest - front
  return [
    others.slice(0, back),
    beside ? [others[back], head, others[back + 1]] : [head],
    others.slice(back + beside),
  ].filter((row) => row.length)
}

function sizeFor(people) {
  const columns = people <= 1 ? 1 : people <= 4 ? 2 : Math.ceil(Math.sqrt(people * 1.5))
  const rows = Math.ceil(Math.max(people, 1) / columns)
  return {
    w: Math.max(SMALLEST.w, columns * PLACE.w + 1),
    d: Math.max(SMALLEST.d, rows * PLACE.d + BACK),
  }
}

function desksIn(people, x, y, w, d) {
  const perRow = Math.max(1, Math.floor((w - 0.6) / PLACE.w))
  const rows = Math.ceil(people.length / perRow)
  return people.map((person, index) => {
    const row = Math.floor(index / perRow)
    const inRow = Math.min(perRow, people.length - row * perRow)
    const step = Math.min((w - 0.6) / inRow, PLACE.w * 1.25)
    return {
      memberId: person.id,
      x: x + w / 2 + ((index % perRow) - (inRow - 1) / 2) * step,
      y: y + BACK + ((row + 0.5) * (d - BACK)) / rows,
    }
  })
}

const sum = (numbers) => numbers.reduce((total, each) => total + each, 0)

/** The most urgent state of the people in a room stands for the room. */
const URGENT = ['needs_help', 'waits_for_you', 'working', 'with_colleagues', 'waiting']

/** @param {string[]} states */
export function roomState(states) {
  return URGENT.find((state) => states.includes(state)) ?? 'free'
}

// --- From metres to the picture -----------------------------------------------------------

const COS = Math.cos(Math.PI / 6)

/** Seen from above at an angle: x goes down to the right, y down to the left, z up. */
export function project(x, y, z = 0, unit = 40) {
  return [(x - y) * COS * unit, (x + y) * 0.5 * unit - z * unit]
}

/** The rectangle around the whole building in the picture. */
export function boundsOf({ width, depth }, wall = 2.95, unit = 40) {
  const left = project(0, depth, 0, unit)[0]
  // The name of the company stands on the ground to the right of the building
  const right = project(width + 2.4, 0, 0, unit)[0]
  const top = project(0, 0, wall, unit)[1]
  const bottom = project(width, depth, 0, unit)[1]
  return { x: left, y: top, w: right - left, h: bottom - top }
}

// --- Looking at it ------------------------------------------------------------------------

/** Everything on the screen, with a little air around it. */
export function fitView(bounds, frame, air = 24) {
  const k = Math.min((frame.w - 2 * air) / bounds.w, (frame.h - 2 * air) / bounds.h)
  return {
    k,
    x: (frame.w - bounds.w * k) / 2 - bounds.x * k,
    y: (frame.h - bounds.h * k) / 2 - bounds.y * k,
  }
}

/** Zoom, and what is under the mouse or the fingers stays there. */
export function zoomAt(view, point, factor, { min, max }) {
  const k = Math.min(max, Math.max(min, view.k * factor))
  const by = k / view.k
  return { k, x: point.x - (point.x - view.x) * by, y: point.y - (point.y - view.y) * by }
}

/** The building can be pushed around, but never off the screen. */
export function keepInside(view, bounds, frame) {
  // At least a third of it stays in the middle of the screen
  const hold = (start, size, room) => Math.min(room * 0.5, Math.max(room * 0.5 - size, start))
  const left = hold(view.x + bounds.x * view.k, bounds.w * view.k, frame.w)
  const top = hold(view.y + bounds.y * view.k, bounds.h * view.k, frame.h)
  return { k: view.k, x: left - bounds.x * view.k, y: top - bounds.y * view.k }
}

/** How near: the pixels that one metre has now decide what can be read. */
export function levelOf(pixelsPerMetre) {
  if (pixelsPerMetre < 25) return 'far'
  return pixelsPerMetre < 72 ? 'near' : 'desk'
}

/**
 * Beside the desk where there is room: right, left, above or below, and where it hides the
 * fewest other desks. Always inside the screen.
 *
 * @param {{ x: number, y: number }[]} [others] the other desks, on the screen
 */
export function cardPlace(desk, card, frame, others = [], gap = 34, edge = 10) {
  const inside = (value, size, room) => Math.min(Math.max(value, edge), room - size - edge)
  const middle = inside(desk.y - card.h * 0.42, card.h, frame.h)
  const x = inside(desk.x - card.w / 2, card.w, frame.w)
  const fitting = [
    desk.x + gap + card.w + edge <= frame.w && { x: desk.x + gap, y: middle, side: 'right' },
    desk.x - gap - card.w >= edge && { x: desk.x - gap - card.w, y: middle, side: 'left' },
    desk.y - gap - card.h >= edge && { x, y: desk.y - gap - card.h, side: 'above' },
    desk.y + gap + card.h + edge <= frame.h && { x, y: desk.y + gap, side: 'below' },
  ].filter(Boolean)
  const hides = (at) =>
    others.filter(
      (other) =>
        other.x > at.x && other.x < at.x + card.w && other.y > at.y && other.y < at.y + card.h,
    ).length
  // The first of those that hide the fewest
  const best = fitting.reduce((found, at) => (hides(at) < hides(found) ? at : found), fitting[0])
  return best ?? { x, y: inside(desk.y + gap, card.h, frame.h), side: 'below' }
}

/** A note flies once for each new hand-over. At the first look everything counts as seen. */
export function newNotes(recent, seen) {
  const keyOf = (each) => `${each.task_id}:${each.what}`
  return {
    notes: seen ? recent.filter((each) => !seen.has(keyOf(each))) : [],
    seen: new Set(recent.map(keyOf)),
  }
}

/** A bow from one desk to another, as a quadratic curve. */
export function bow(from, to) {
  const far = Math.hypot(to.x - from.x, to.y - from.y)
  return { x: (from.x + to.x) / 2, y: Math.min(from.y, to.y) - far * 0.28 }
}
