/** Draft C: the same plan straight from above, like a floor plan on paper. */

import { darker, portrait } from './people.js'
import { floorOf } from './draw-tilted.js'

export const UNIT = 40
const n = (metres) => (metres * UNIT).toFixed(1)
const rect = (x, y, w, d, fill, round = 0, more = '') =>
  `<rect x="${n(x)}" y="${n(y)}" width="${n(w)}" height="${n(d)}" rx="${round}" fill="${fill}" ${more}/>`
const round = (x, y, r, fill) => `<circle cx="${n(x)}" cy="${n(y)}" r="${n(r)}" fill="${fill}"/>`

const plant = (x, y) => round(x, y, 0.34, '#4fa56f') + round(x - 0.08, y - 0.08, 0.2, '#79c592')
function shelf(x, y, w) {
  let out = rect(x, y, w, 0.5, '#b08a5c', 3)
  for (let i = 0, at = x + 0.1; at < x + w - 0.3; i += 1, at += 0.42) {
    out += rect(at, y + 0.1, 0.32, 0.3, ['#e9b384', '#9cc5b0', '#f2d6a2', '#c9b6df'][i % 4], 2)
  }
  return out
}
const cartons = (x, y) => rect(x, y, 0.8, 0.8, '#d5a873', 2) + rect(x + 0.34, y, 0.12, 0.8, '#f3dfb8') + rect(x + 0.9, y + 0.1, 0.6, 0.6, '#c99b65', 2)
const table = (x, y, w) => rect(x, y, w, 0.75, '#c79c68', 4) + [0.4, 0.9, 1.4, 1.9].filter((at) => at < w - 0.2).map((at, i) => round(x + at, y + 0.38, 0.15, ['#f7ead0', '#e8a48f', '#b8d8c4', '#cdb9e3'][i])).join('')

const THINGS = {
  leadership: (r) => plant(r.x + 0.7, r.y + 0.7) + rect(r.x + r.w - 2.6, r.y + 0.4, 2, 0.8, '#3f8f74', 8) + round(r.x + r.w - 1.6, r.y + 1.9, 0.45, '#d9b485'),
  inventory: (r) => shelf(r.x + 0.4, r.y + 0.3, r.w * 0.55) + cartons(r.x + r.w - 2, r.y + 0.35),
  procurement: (r) => cartons(r.x + r.w - 2, r.y + 0.35) + rect(r.x + 0.5, r.y + 0.3, 1, 0.5, '#b7c9bf', 3),
  production: (r) => table(r.x + 0.5, r.y + 0.35, r.w * 0.6) + plant(r.x + r.w - 0.7, r.y + 0.7),
  sales: (r) => table(r.x + 0.5, r.y + 0.35, r.w * 0.45) + plant(r.x + r.w - 0.7, r.y + 0.7),
  finance: (r) => rect(r.x + r.w - 1.6, r.y + 0.35, 1, 0.9, '#5d6f7b', 4) + round(r.x + r.w - 1.1, r.y + 0.8, 0.22, '#dfe7ea') + rect(r.x + 0.5, r.y + 0.3, 1.8, 0.35, '#ffffff', 3),
  other: (r) => plant(r.x + r.w - 0.7, r.y + 0.7) + rect(r.x + 0.5, r.y + 0.3, 1, 0.5, '#d8c7a6', 3),
}

export function drawOffice(plan, looks) {
  const { width: w, depth: d } = plan
  const head = plan.rooms.find((room) => room.isHead)
  const door = head.x + head.w / 2
  let out = rect(door - 1, d, 2, 30, '#efe8d6') + rect(-0.5, -0.35, w + 1.2, d + 1.1, '#1d3a2c', 16, 'opacity=".09"')
  out += rect(-0.18, -0.18, w + 0.36, d + 0.36, '#ffffff', 12)
  plan.rooms.forEach((room, index) => {
    const floor = floorOf(room.key, index)
    out += `<g class="floor" data-floor="${room.id}">${rect(room.x + 0.08, room.y + 0.08, room.w - 0.16, room.d - 0.16, floor, 6)}
      <rect class="alert" x="${n(room.x + 0.16)}" y="${n(room.y + 0.16)}" width="${n(room.w - 0.32)}" height="${n(room.d - 0.32)}" rx="5"/></g>`
    out += (THINGS[room.key] ?? THINGS.other)(room)
    out += `<text class="room-name" x="${n(room.x + 0.4)}" y="${n(room.y + room.d - 0.4)}" font-size="19" fill="${darker(floor, -0.5)}">${room.name}</text>`
    // Openings, so that one can walk from room to room
    if (room.y > 0.01) out += rect(room.x + room.w / 2 - 0.7, room.y - 0.12, 1.4, 0.24, floor)
    if (room.x > 0.01) out += rect(room.x - 0.12, room.y + room.d - 1.9, 0.24, 1.3, floor)
    for (const desk of room.desks) {
      out += `<g class="place" data-place="${desk.memberId}">${rect(desk.x - 1, desk.y - 0.1, 2, 0.95, '#1d3a2c', 6, 'opacity=".1"')}${rect(desk.x - 1.02, desk.y - 0.2, 2.04, 0.9, '#dcb98a', 6)}
        <ellipse class="pool" cx="${n(desk.x - 0.5)}" cy="${n(desk.y + 0.2)}" rx="26" ry="16" fill="#ffd977"/>
        ${rect(desk.x - 0.35, desk.y - 0.05, 0.7, 0.48, '#41514a', 3)}${rect(desk.x + 0.5, desk.y, 0.34, 0.44, '#ffffff', 2)}${round(desk.x - 0.76, desk.y + 0.14, 0.11, '#38463f')}
        <g transform="translate(${n(desk.x - 0.62)} ${n(desk.y - 1.36)})">${portrait(looks[desk.memberId], 50).replace('id="round"', `id="r-${desk.memberId}"`).replace('#round', `#r-${desk.memberId}`)}</g></g>`
    }
  })
  out += rect(door - 1, d - 0.16, 2, 0.4, '#efe8d6')
  return out
}

export const boundsOfFlat = (plan) => ({ x: -0.4 * UNIT, y: -0.4 * UNIT, w: (plan.width + 0.8) * UNIT, h: (plan.depth + 1.9) * UNIT })
export const headOf = (desk) => [desk.x * UNIT, (desk.y - 1.4) * UNIT]
export const deskOf = (desk) => [desk.x * UNIT, (desk.y - 0.3) * UNIT]
export const signOf = (room) => [(room.x + room.w / 2) * UNIT, (room.y + 0.1) * UNIT]
export const doorOf = (plan) => {
  const head = plan.rooms.find((room) => room.isHead)
  return [(head.x + head.w / 2) * UNIT, (plan.depth + 1.1) * UNIT]
}
