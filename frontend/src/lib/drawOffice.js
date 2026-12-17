/**
 * The office seen from above at an angle, drawn flat (draft A, decision D97). Everything here
 * becomes one SVG that does not change any more; only a few classes do (a lamp goes on, a floor
 * lights up). The SVG goes into the page as markup, so every word from a person is escaped.
 */

import { darker, figure } from './figures.js'
import { project } from './office.js'

export const UNIT = 40
const ESCAPED = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }
const escape = (words) => String(words).replace(/[&<>"']/g, (sign) => ESCAPED[sign])
const WALL = 2.95
const GLASS = 1.15
const at = (x, y, z = 0) => project(x, y, z, UNIT)
const dots = (corners) => corners.map((c) => at(...c).map((n) => n.toFixed(1)).join(',')).join(' ')

const face = (corners, fill, more = '') =>
  `<polygon points="${dots(corners)}" fill="${fill}" ${more}/>`
const line = (corners, colour, width, more = '') =>
  `<polyline points="${dots(corners)}" fill="none" stroke="${colour}" stroke-width="${width}" ${more}/>`

/** The light comes from the left: the top is light, the right side dark. */
function box(x, y, z, w, d, h, colour, more = '') {
  return (
    face([[x, y + d, z], [x + w, y + d, z], [x + w, y + d, z + h], [x, y + d, z + h]], colour, more) +
    face([[x + w, y, z], [x + w, y + d, z], [x + w, y + d, z + h], [x + w, y, z + h]], darker(colour, -0.17), more) +
    face([[x, y, z + h], [x + w, y, z + h], [x + w, y + d, z + h], [x, y + d, z + h]], darker(colour, 0.22), more)
  )
}

function can(x, y, z, r, h, colour, top = darker(colour, 0.25)) {
  const [bx, by] = at(x, y, z)
  const [, ty] = at(x, y, z + h)
  const rx = r * UNIT * 1.2247
  const ry = r * UNIT * 0.7071
  return `<path d="M${bx - rx} ${ty}V${by}A${rx} ${ry} 0 0 0 ${bx + rx} ${by}V${ty}z" fill="${colour}"/>
    <path d="M${bx + rx * 0.25} ${ty}V${by + ry * 0.97}A${rx} ${ry} 0 0 0 ${bx + rx} ${by}V${ty}z" fill="${darker(colour, -0.16)}"/>
    <ellipse cx="${bx}" cy="${ty}" rx="${rx}" ry="${ry}" fill="${top}"/>`
}

/** A flat shadow on the floor. */
const shadow = (x, y, w, d) =>
  face([[x, y, 0], [x + w, y, 0], [x + w, y + d, 0], [x, y + d, 0]], '#1d3a2c', 'opacity=".1"')

/** A picture on a wall at the back. */
const onWall = (y, x0, x1, z0, z1, fill, more) =>
  face([[x0, y, z0], [x1, y, z0], [x1, y, z1], [x0, y, z1]], fill, more)

// --- Furniture ----------------------------------------------------------------------------

function plant(x, y, size = 1) {
  const [px, py] = at(x, y, 0.42 * size)
  const leaf = (turn, long, colour) =>
    `<path d="M0 0q${-7 * size} ${-long * 0.55} 0 ${-long}q${7 * size} ${long * 0.45} 0 ${long}" fill="${colour}" transform="rotate(${turn})"/>`
  return (
    shadow(x - 0.22, y - 0.15, 0.6, 0.6) +
    can(x, y, 0, 0.2 * size, 0.42 * size, '#d08a5b', '#6b4a35') +
    `<g transform="translate(${px} ${py})">${leaf(-62, 24 * size, '#3f8f5f')}${leaf(58, 25 * size, '#2f7a50')}${leaf(-34, 34 * size, '#4fa56f')}${leaf(30, 35 * size, '#3a8a5b')}${leaf(-4, 41 * size, '#58b27a')}</g>`
  )
}

function candle(x, y, z, r, h, colour) {
  const [fx, fy] = at(x, y, z + h)
  return (
    can(x, y, z, r, h, colour) +
    `<path d="M${fx} ${fy - 11}q4.500 6.500 0 10q-4.500 -3.500 0 -10z" fill="#f6a723"/><path d="M${fx} ${fy - 6}q2 3 0 5q-2 -2 0 -5z" fill="#fff3c4"/>`
  )
}

const GOODS = ['#e9b384', '#f2d6a2', '#9cc5b0', '#d98f7a', '#c9b6df', '#f0e3cf', '#86b3cf']
function shelf(x, y, w) {
  let out = shadow(x, y + 0.4, w, 0.45)
  out += face([[x, y, 0], [x + w, y, 0], [x + w, y, 2], [x, y, 2]], '#cdb892', 'opacity=".55"')
  let pick = 0
  for (const z of [0.12, 0.78, 1.44]) {
    out += box(x, y, z, w, 0.5, 0.07, '#b08a5c')
    for (let place = x + 0.12; place < x + w - 0.3; place += 0.46) {
      const colour = GOODS[(pick * 5 + Math.round(z * 10)) % GOODS.length]
      const high = 0.26 + ((pick * 7) % 3) * 0.08
      if (pick % 4 !== 2) out += box(place, y + 0.1, z + 0.07, 0.34, 0.32, high, colour)
      else out += can(place + 0.17, y + 0.26, z + 0.07, 0.13, 0.34, '#f5efe2')
      pick += 1
    }
  }
  out += box(x - 0.06, y + 0.42, 0, 0.08, 0.1, 2.05, '#8f6d45') + box(x + w - 0.02, y + 0.42, 0, 0.08, 0.1, 2.05, '#8f6d45')
  return out
}

function carton(x, y, z, size) {
  const colour = '#d5a873'
  const t = size * 0.42
  return (
    box(x, y, z, size, size, size * 0.78, colour) +
    face([[x + t, y, z + size * 0.78], [x + t + size * 0.16, y, z + size * 0.78], [x + t + size * 0.16, y + size, z + size * 0.78], [x + t, y + size, z + size * 0.78]], '#f3dfb8')
  )
}

const cartons = (x, y) =>
  shadow(x - 0.1, y + 0.1, 1.9, 1.1) + carton(x, y, 0, 0.85) + carton(x + 0.95, y + 0.1, 0, 0.7) + carton(x + 0.12, y + 0.08, 0.66, 0.62)

/** What lies on the counters and the bench, by the kind of business. */
function goods(kind, x, y, z, i, candleLook) {
  if (kind === 'candles') return candle(x, y, z, ...candleLook)
  if (kind === 'screens') {
    const glass = ['#8fc3d9', '#b8d8c4', '#cdb9e3'][i % 3]
    return box(x - 0.14, y, z, 0.3, 0.06, 0.24, '#41514a') +
      face([[x - 0.11, y + 0.061, z + 0.03], [x + 0.13, y + 0.061, z + 0.03], [x + 0.13, y + 0.061, z + 0.21], [x - 0.11, y + 0.061, z + 0.21]], glass)
  }
  return box(x - 0.13, y - 0.1, z, 0.26, 0.26, 0.17 + (i % 3) * 0.05, ['#d9b485', '#c79c68', '#e3c597'][i % 3])
}

function bench(x, y, w, kind) {
  const top = 0.78
  let out = shadow(x, y + 0.2, w, 0.95)
  out += box(x + 0.05, y + 0.1, 0, 0.12, 0.7, top, '#8f6d45') + box(x + w - 0.17, y + 0.1, 0, 0.12, 0.7, top, '#8f6d45')
  out += box(x, y, top, w, 0.9, 0.09, '#c79c68')
  const z = top + 0.09
  out += can(x + 0.5, y + 0.4, z, 0.26, 0.36, '#9fb0b8', '#f7e2b4') + can(x + 1.2, y + 0.4, z, 0.22, 0.3, '#9fb0b8', '#eab8a6')
  const colours = ['#f7ead0', '#e8a48f', '#b8d8c4', '#f7ead0', '#cdb9e3']
  for (let i = 0, place = x + 1.75; place < x + w - 0.15; i += 1, place += 0.36) {
    out += goods(kind, place, y + 0.42, z, i, [0.11, 0.26 + (i % 3) * 0.08, colours[i % colours.length]])
  }
  return out
}

/** With a roof only at the wall at the back: in front it would hide the desks behind it. */
function counter(x, y, w, roof, kind) {
  let out = shadow(x, y + 0.6, w, 0.9)
  const stripes = Math.max(4, Math.round(w / 0.42))
  const step = w / stripes
  if (roof) out += box(x + 0.05, y + 0.1, 0, 0.09, 0.09, 2.1, '#b98d5b') + box(x + w - 0.14, y + 0.1, 0, 0.09, 0.09, 2.1, '#b98d5b')
  for (let i = 0; roof && i < stripes; i += 1) {
    const from = x + i * step
    out += face([[from, y, 2.2], [from + step, y, 2.2], [from + step, y + 0.95, 1.85], [from, y + 0.95, 1.85]], i % 2 ? '#ffffff' : '#2f9e77')
    out += face([[from, y + 0.95, 1.85], [from + step, y + 0.95, 1.85], [from + step, y + 0.95, 1.66], [from, y + 0.95, 1.66]], i % 2 ? '#e8eeea' : '#24805f')
  }
  out += box(x + 0.1, y + 0.5, 0, w - 0.2, 0.6, 0.85, '#eadbc0') + box(x, y + 0.42, 0.85, w, 0.75, 0.07, '#b98d5b')
  for (let i = 0, place = x + 0.4; place < x + w - 0.2; i += 1, place += 0.5) {
    out += goods(kind, place, y + 0.78, 0.92, i, [0.12, 0.2 + (i % 2) * 0.12, ['#e8a48f', '#f7ead0', '#b8d8c4'][i % 3]])
  }
  return out
}

function safe(x, y) {
  const ring = Array.from({ length: 18 }, (_, i) => {
    const turn = (i / 18) * Math.PI * 2
    return [x + 0.5 + Math.cos(turn) * 0.2, y + 0.9, 0.62 + Math.sin(turn) * 0.2]
  })
  return (
    shadow(x, y + 0.2, 1.1, 0.95) + box(x, y, 0, 1, 0.9, 1.2, '#5d6f7b') +
    face([[x + 0.1, y + 0.9, 0.1], [x + 0.9, y + 0.9, 0.1], [x + 0.9, y + 0.9, 1.1], [x + 0.1, y + 0.9, 1.1]], '#6f828f') +
    face(ring, '#dfe7ea') + box(x + 0.15, y + 0.2, 1.2, 0.5, 0.4, 0.14, '#f4f1e6') + box(x + 0.2, y + 0.25, 1.34, 0.45, 0.35, 0.1, '#cfe0d6')
  )
}

function cabinet(x, y, colour = '#b7c9bf') {
  const drawer = (z) =>
    face([[x + 0.08, y + 0.6, z], [x + 0.82, y + 0.6, z], [x + 0.82, y + 0.6, z + 0.36], [x + 0.08, y + 0.6, z + 0.36]], darker(colour, 0.3)) +
    face([[x + 0.34, y + 0.6, z + 0.2], [x + 0.56, y + 0.6, z + 0.2], [x + 0.56, y + 0.6, z + 0.26], [x + 0.34, y + 0.6, z + 0.26]], darker(colour, -0.35))
  return shadow(x, y + 0.2, 1, 0.6) + box(x, y, 0, 0.9, 0.6, 1.3, colour) + drawer(0.06) + drawer(0.47) + drawer(0.88)
}

/** Between two rooms there is only glass, so a board stands there on legs. */
const legs = (y, x, w) =>
  y < 0.01 ? '' : line([[x + 0.15, y, 1.1], [x + 0.15, y, 0]], '#9aaba1', 3) + line([[x + w - 0.15, y, 1.1], [x + w - 0.15, y, 0]], '#9aaba1', 3)

function chart(wall, x) {
  const bars = [0.3, 0.5, 0.42, 0.68, 0.82]
  const y = wall < 0.01 ? wall : wall + 0.35
  return (
    legs(y, x, 1.9) + onWall(y, x, x + 1.9, 1.05, 2.2, '#c6d2ca') + onWall(y, x + 0.06, x + 1.84, 1.11, 2.14, '#ffffff') +
    bars.map((high, i) => onWall(y, x + 0.22 + i * 0.32, x + 0.42 + i * 0.32, 1.22, 1.22 + high, i === 4 ? '#2f9e77' : '#b6dccb')).join('')
  )
}

function map(wall, x) {
  const y = wall < 0.01 ? wall : wall + 0.35
  const stops = [[0.25, 1.4], [0.75, 1.85], [1.2, 1.45], [1.6, 1.9]].map(([dx, z]) => [x + dx, y, z])
  return (
    legs(y, x, 1.9) + onWall(y, x, x + 1.9, 1.05, 2.2, '#b98d5b') + onWall(y, x + 0.07, x + 1.83, 1.12, 2.13, '#eaf3e6') +
    onWall(y, x + 0.07, x + 0.8, 1.12, 1.6, '#cfe3cf') + onWall(y, x + 1.1, x + 1.83, 1.6, 2.13, '#cfe0ee') +
    line(stops, '#d9773f', 2, 'stroke-dasharray="4 3"') +
    stops.map((stop) => `<circle cx="${at(...stop)[0]}" cy="${at(...stop)[1]}" r="3.200" fill="#d9773f"/>`).join('')
  )
}

function poster(wall, x, colour) {
  const y = wall < 0.01 ? wall : wall + 0.35
  return legs(y, x, 0.95) + onWall(y, x, x + 0.95, 1.05, 2.2, '#ffffff') + onWall(y, x + 0.08, x + 0.87, 1.15, 2.1, colour) +
    onWall(y, x + 0.2, x + 0.75, 1.3, 1.42, '#ffffff', 'opacity=".8"') + onWall(y, x + 0.2, x + 0.6, 1.5, 1.6, '#ffffff', 'opacity=".8"')
}

function screenWall(wall, x) {
  const y = wall < 0.01 ? wall : wall + 0.35
  return legs(y, x, 2.2) + onWall(y, x, x + 2.2, 1, 2.2, '#2c3b36') + onWall(y, x + 0.08, x + 2.12, 1.07, 2.13, '#e9f4ef') +
    onWall(y, x + 0.2, x + 0.9, 1.2, 2, '#9fd3bd') + onWall(y, x + 1.05, x + 2, 1.65, 2, '#f0c9a5') + onWall(y, x + 1.05, x + 2, 1.2, 1.5, '#cfe0ee')
}

function sofa(x, y) {
  const c = '#3f8f74'
  return shadow(x, y + 0.15, 2, 0.9) + box(x, y, 0, 2, 0.25, 0.85, c) + box(x, y + 0.2, 0, 2, 0.65, 0.42, darker(c, 0.1)) +
    box(x - 0.12, y, 0, 0.2, 0.85, 0.6, c) + box(x + 1.92, y, 0, 0.2, 0.85, 0.6, c) + box(x + 0.25, y + 0.2, 0.42, 0.45, 0.14, 0.34, '#f2cf86')
}

function tableRound(x, y) {
  return shadow(x - 0.6, y - 0.35, 1.3, 1.2) + can(x, y, 0, 0.1, 0.5, '#8f6d45') + can(x, y, 0.5, 0.58, 0.07, '#d9b485') +
    can(x - 0.15, y - 0.05, 0.57, 0.08, 0.12, '#ffffff', '#8a5a3a') + box(x + 0.02, y + 0.05, 0.57, 0.34, 0.26, 0.03, '#f7faf7')
}

/** What stands in a room. It only knows the kind of department, not the business. */
const FURNITURE = {
  leadership: (r) => plant(r.x + 0.75, r.y + 0.8, 1.15) + sofa(r.x + r.w - 2.9, r.y + 0.55) + tableRound(r.x + r.w - 1.9, r.y + 2.2),
  inventory: (r) => shelf(r.x + 0.5, r.y + 0.12, r.w * 0.56) + cartons(r.x + r.w - 2.35, r.y + 0.35),
  procurement: (r) => map(r.y, r.x + 0.8) + cartons(r.x + r.w - 2.5, r.y + 0.3) + cabinet(r.x + r.w - 3.9, r.y + 0.12),
  production: (r, kind) => bench(r.x + 0.6, r.y + 0.35, r.w * 0.62, kind) + plant(r.x + r.w - 0.7, r.y + 0.7, 0.9),
  sales: (r, kind) => counter(r.x + 0.6, r.y + 0.12, Math.min(3.6, r.w * 0.5), r.y < 0.01, kind) + (r.y < 0.01 ? poster(r.y, r.x + r.w - 2.3, '#e8a48f') : '') + plant(r.x + r.w - 0.7, r.y + 0.7),
  finance: (r) => chart(r.y, r.x + 0.7) + safe(r.x + r.w - 1.7, r.y + 0.2) + cabinet(r.x + r.w - 2.95, r.y + 0.12),
  service: (r) => screenWall(r.y, r.x + 0.7) + plant(r.x + r.w - 0.7, r.y + 0.7) + cabinet(r.x + r.w - 2.4, r.y + 0.12, '#cdbfe0'),
  other: (r) => poster(r.y, r.x + 0.8, '#9cc5d8') + cabinet(r.x + 2.3, r.y + 0.12, '#d8c7a6') + plant(r.x + r.w - 0.7, r.y + 0.7),
}

const FLOORS = { leadership: '#ecdcbd', inventory: '#d3e6ef', procurement: '#f4e0c5', production: '#f5d5c6', sales: '#d3ebdc', finance: '#e2daee', service: '#dbe3f3' }
const MORE_FLOORS = ['#f4eabf', '#d2eaea', '#f1d8df', '#e3ecd0']
export const floorOf = (key, index) => FLOORS[key] ?? MORE_FLOORS[index % MORE_FLOORS.length]

// --- A desk with somebody at it -----------------------------------------------------------

function place({ memberId, x, y }, look) {
  const [fx, fy] = at(x, y - 0.6)
  const top = 0.72
  const [lx, ly] = at(x - 0.78, y + 0.12, top + 0.07)
  return `<g class="place" data-place="${escape(memberId)}">
    ${shadow(x - 1, y + 0.05, 2.15, 1)}
    ${box(x - 0.34, y - 1.02, 0.42, 0.68, 0.12, 0.72, '#5d6f68')}
    <g transform="translate(${fx.toFixed(1)} ${fy.toFixed(1)})">${figure(look)}</g>
    ${box(x - 0.95, y - 0.08, 0, 0.1, 0.8, top, '#b08a5c')}${box(x + 0.85, y - 0.08, 0, 0.1, 0.8, top, '#b08a5c')}
    ${box(x - 1.02, y - 0.12, top, 2.04, 0.9, 0.07, '#dcb98a')}
    ${face([[x + 0.5, y + 0.16, top + 0.08], [x + 0.84, y + 0.16, top + 0.08], [x + 0.84, y + 0.58, top + 0.08], [x + 0.5, y + 0.58, top + 0.08]], '#ffffff')}
    <ellipse class="pool" cx="${lx + 17}" cy="${ly + 11}" rx="27" ry="13" fill="#ffd977"/>
    ${face([[x - 0.42, y + 0.36, top + 0.08], [x + 0.34, y + 0.36, top + 0.08], [x + 0.34, y + 0.5, top + 0.56], [x - 0.42, y + 0.5, top + 0.56]], '#41514a')}
    ${face([[x - 0.42, y + 0.36, top + 0.08], [x + 0.34, y + 0.36, top + 0.08], [x + 0.34, y + 0.42, top + 0.11], [x - 0.42, y + 0.42, top + 0.11]], '#2b3833')}
    <g transform="translate(${lx} ${ly})"><ellipse rx="7" ry="4" fill="#38463f"/><path d="M0 -1v-18l9 -8" fill="none" stroke="#38463f" stroke-width="2.200"/>
      <path class="cone" d="M12 -25l-8 32h30z" fill="#ffe39b"/><path class="shade" d="M3 -25l8 -8 8 11z"/></g>
  </g>`
}

// --- Walls --------------------------------------------------------------------------------

function backWalls(plan) {
  const { width: w, depth: d } = plan
  let out = face([[-0.22, -0.22, WALL], [w, -0.22, WALL], [w, 0, WALL], [0, 0, WALL], [0, d, WALL], [-0.22, d, WALL]], '#ffffff')
  out += face([[0, 0, 0], [w, 0, 0], [w, 0, WALL], [0, 0, WALL]], '#f8fbf7')
  out += face([[0, 0, 0], [0, d, 0], [0, d, WALL], [0, 0, WALL]], '#e6eee8')
  out += face([[0, 0, 0], [w, 0, 0], [w, 0, 0.16], [0, 0, 0.16]], '#dfe8e1') + face([[0, 0, 0], [0, d, 0], [0, d, 0.16], [0, 0, 0.16]], '#d2ddd5')
  out += face([[w, -0.22, 0], [w, 0, 0], [w, 0, WALL], [w, -0.22, WALL]], '#d5e0d8') + face([[-0.22, d, 0], [0, d, 0], [0, d, WALL], [-0.22, d, WALL]], '#eef4ef')
  return out
}

/** Windows in the wall on the left, between the things that stand there. */
function leftWindows(room) {
  const count = Math.max(1, Math.floor(room.d / 3))
  const step = room.d / count
  return Array.from({ length: count }, (_, i) => {
    const from = room.y + i * step + step / 2 - 0.75
    const to = from + 1.5
    const glass = (a, b, z0, z1, fill) => face([[0, a, z0], [0, b, z0], [0, b, z1], [0, a, z1]], fill)
    return (
      glass(from - 0.08, to + 0.08, 0.92, 2.18, '#ffffff') + glass(from, to, 1, 2.1, '#bfe0ee') + glass(from, to, 1, 1.4, '#cfe9d8') +
      glass(from + 0.7, from + 0.78, 1, 2.1, '#ffffff')
    )
  }).join('')
}

/** A patch of sun on the floor. */
const sun = (room) =>
  leftSun(room).map(([y0, y1]) => face([[0.9, y0 + 0.5, 0], [3.1, y0 + 1.3, 0], [3.1, y1 + 1.3, 0], [0.9, y1 + 0.5, 0]], '#ffffff', 'opacity=".34"')).join('')
function leftSun(room) {
  const count = Math.max(1, Math.floor(room.d / 3))
  const step = room.d / count
  return Array.from({ length: count }, (_, i) => [room.y + i * step + step / 2 - 0.75, room.y + i * step + step / 2 + 0.2])
}

function glassAlongX(x0, x1, y) {
  return face([[x0, y, 0], [x1, y, 0], [x1, y, GLASS], [x0, y, GLASS]], '#ffffff', 'opacity=".26"') +
    box(x0, y - 0.05, GLASS, x1 - x0, 0.1, 0.07, '#ffffff') + line([[x0, y, 0], [x1, y, 0]], '#ffffff', 2.5)
}
function glassAlongY(x, y0, y1) {
  return face([[x, y0, 0], [x, y1, 0], [x, y1, GLASS], [x, y0, GLASS]], '#f3f8f5', 'opacity=".26"') +
    box(x - 0.05, y0, GLASS, 0.1, y1 - y0, 0.07, '#f4f8f5') + line([[x, y0, 0], [x, y1, 0]], '#ffffff', 2.5)
}

// --- The ground outside -------------------------------------------------------------------

function tree(x, y, size) {
  const [px, py] = at(x, y)
  const r = 24 * size
  return `<ellipse cx="${px + r * 0.5}" cy="${py + 2}" rx="${r * 1.2}" ry="${r * 0.5}" fill="#1d3a2c" opacity=".1"/>
    <path d="M${px - 3 * size} ${py}v${-22 * size}h${6 * size}v${22 * size}z" fill="#8a6847"/>
    <circle cx="${px + r * 0.35}" cy="${py - 38 * size}" r="${r * 0.85}" fill="#5f9f72"/><circle cx="${px - r * 0.3}" cy="${py - 44 * size}" r="${r}" fill="#74b486"/>
    <circle cx="${px - r * 0.5}" cy="${py - 54 * size}" r="${r * 0.55}" fill="#8fc79c"/>`
}

function ground(plan, name) {
  const { width: w, depth: d } = plan
  const head = plan.rooms.find((room) => room.isHead)
  const door = head.x + head.w / 2
  const far = 40
  const [tx, ty] = at(w + 1.35, d - 0.9)
  let out = face([[door - 1.1, d, 0], [door + 1.1, d, 0], [door + 1.1, d + far, 0], [door - 1.1, d + far, 0]], '#f1ead9')
  for (let i = 1; i < 14; i += 1) out += line([[door - 1.1, d + i * 1.1, 0], [door + 1.1, d + i * 1.1, 0]], '#e2d8c1', 2)
  out += face([[0.5, d + 0.4, -0.4], [w + 0.2, d + 0.4, -0.4], [w + 0.2, 0.7, -0.4], [w + 1.5, 0.7, -0.4], [w + 1.5, d + 1.6, -0.4], [1.2, d + 1.6, -0.4]], '#1d3a2c', 'opacity=".09"')
  // A long name is written smaller, so that it ends where the building ends
  const words = name.replace(/ \(sample\)$/, '')
  const size = Math.min(46, Math.round((d * UNIT) / (words.length * 0.55)))
  out += `<text class="name" transform="matrix(.866 -.5 .866 .5 ${tx} ${ty})" font-size="${size}">${escape(words)}</text>`
  const trees = [[-3, 2, 1.2], [-2.4, d * 0.6, 0.9], [2.5, -3, 1], [w * 0.55, -2.6, 1.25], [w + 3.6, -1.6, 1.1], [w + 5, d * 0.5, 1.35], [1.5, d + 4.5, 1.15], [-2.5, d + 2.6, 1], [w * 0.86, d + 4.2, 1.2]]
  return { under: out, behind: trees.filter(([x, y]) => x + y < (w + d) * 0.5).map((t) => tree(...t)).join(''), before: trees.filter(([x, y]) => x + y >= (w + d) * 0.5).map((t) => tree(...t)).join('') }
}

// --- All of it ----------------------------------------------------------------------------

export function drawOffice(plan, looks, companyName, officeGoods = 'boxes') {
  const { width: w, depth: d } = plan
  const outside = ground(plan, companyName)
  let out = outside.under + outside.behind
  out += box(0, 0, -0.4, w, d, 0.4, '#cfdcd1')
  plan.rooms.forEach((room, index) => {
    const floor = floorOf(room.key, index)
    const { x, y } = room
    out += `<g class="floor" data-floor="${escape(room.id)}">`
    out += face([[x, y, 0], [x + room.w, y, 0], [x + room.w, y + room.d, 0], [x, y + room.d, 0]], floor)
    for (let at = y + 1; at < y + room.d; at += 1) out += line([[x, at, 0], [x + room.w, at, 0]], darker(floor, -0.06), 1)
    out += `<polygon class="alert" points="${dots([[x + 0.14, y + 0.14, 0], [x + room.w - 0.14, y + 0.14, 0], [x + room.w - 0.14, y + room.d - 0.14, 0], [x + 0.14, y + room.d - 0.14, 0]])}"/>`
    if (y > 0.01) {
      const [nx, ny] = at(x + 0.35, y + room.d - 0.28)
      out += `<text class="room-name" transform="matrix(.866 .5 -.866 .5 ${nx.toFixed(1)} ${ny.toFixed(1)})" font-size="${room.w > 6 ? 27 : 22}" fill="${darker(floor, -0.45)}">${escape(room.name)}</text>`
    }
    out += '</g>'
    if (room.isHead) {
      const c = [x + room.w / 2, y + room.d * 0.62]
      out += face([[c[0] - 2.1, c[1] - 1.55, 0], [c[0] + 2.1, c[1] - 1.55, 0], [c[0] + 2.1, c[1] + 1.35, 0], [c[0] - 2.1, c[1] + 1.35, 0]], '#2f8f70')
      out += face([[c[0] - 1.9, c[1] - 1.36, 0], [c[0] + 1.9, c[1] - 1.36, 0], [c[0] + 1.9, c[1] + 1.16, 0], [c[0] - 1.9, c[1] + 1.16, 0]], '#3fa383')
    }
  })
  out += backWalls(plan)
  plan.rooms.forEach((room, index) => {
    if (room.x < 0.01) out += leftWindows(room) + sun(room)
    if (room.y < 0.01) {
      const [nx, ny] = at(room.x + 0.5, 0, 2.36)
      out += `<text class="wall-name" transform="matrix(.866 .5 0 1 ${nx.toFixed(1)} ${ny.toFixed(1)})" font-size="${room.w > 6 ? 21 : 17}" fill="${darker(floorOf(room.key, index), -0.5)}">${escape(room.name)}</text>`
    }
  })
  for (const room of plan.rooms) {
    if (room.y > 0.01) {
      const gap = room.x + room.w * 0.5
      out += glassAlongX(room.x + 0.02, gap - 0.8, room.y) + glassAlongX(gap + 0.8, room.x + room.w, room.y)
    }
    if (room.x > 0.01) out += glassAlongY(room.x, room.y, room.y + room.d - 2)
    out += (FURNITURE[room.key] ?? FURNITURE.other)(room, officeGoods)
    for (const desk of room.desks) out += place(desk, looks[desk.memberId])
  }
  return out + outside.before
}

export const headOf = (desk) => at(desk.x, desk.y - 0.6, 1.95)
export const deskOf = (desk) => at(desk.x, desk.y - 0.1, 0.95)
/** On the floor in front, where no desk stands and no name is written on a wall. */
export const signOf = (room) => at(room.x + room.w * 0.72, room.y + room.d - 0.35, 0)
export const doorOf = (plan) => {
  const head = plan.rooms.find((room) => room.isHead)
  return at(head.x + head.w / 2, plan.depth + 1.5, 0)
}
