/**
 * Draft B: the same office as a real room, with Three.js. Everything that never changes is one
 * single mesh, so that a small laptop can draw it. A new picture is only made when something moves.
 */

import {
  BufferAttribute, BufferGeometry, CanvasTexture, Color, ConeGeometry, CylinderGeometry, DirectionalLight, DoubleSide,
  Group, HemisphereLight, Matrix4, Mesh, MeshBasicMaterial, MeshLambertMaterial, PCFSoftShadowMap, PerspectiveCamera,
  PlaneGeometry, Scene, SphereGeometry, SRGBColorSpace, TorusGeometry, Vector3, WebGLRenderer,
} from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { floorOf } from './draw-tilted.js'
import { darker } from './people.js'

const WALL = 2.95
const GLASS = 1.15
const GROUND = '#dcebdd'
const calm = matchMedia('(prefers-reduced-motion: reduce)')

// --- Collecting coloured shapes -----------------------------------------------------------

/** Shapes with a colour in every corner, put together into one. In the plan y goes to the front, here that is z. */
function collector() {
  const parts = []
  const add = (geometry, colour, matrix) => {
    const shape = geometry.index ? geometry.toNonIndexed() : geometry
    shape.deleteAttribute('uv')
    if (matrix) shape.applyMatrix4(matrix)
    const { r, g, b } = new Color(colour)
    const colours = new Float32Array(shape.attributes.position.count * 3)
    for (let i = 0; i < colours.length; i += 3) colours.set([r, g, b], i)
    shape.setAttribute('color', new BufferAttribute(colours, 3))
    parts.push(shape)
  }
  const move = (x, y, z) => new Matrix4().makeTranslation(x, z, y)
  return {
    add,
    move,
    /** A box from its corner at the back on the left, as in draft A. */
    box(x, y, z, w, d, h, colour, round = 0.03) {
      const radius = Math.min(round, w / 2.1, d / 2.1, h / 2.1)
      add(new RoundedBoxGeometry(w, h, d, 1, radius), colour, move(x + w / 2, y + d / 2, z + h / 2))
    },
    can(x, y, z, r, h, colour, top = r) {
      add(new CylinderGeometry(top, r, h, 16), colour, move(x, y, z + h / 2))
    },
    ball(x, y, z, r, colour, high = 1) {
      add(new SphereGeometry(r, 16, 12), colour, move(x, y, z).multiply(new Matrix4().makeScale(1, high, 1)))
    },
    mesh(material) {
      const geometry = parts.length ? mergeGeometries(parts) : new BufferGeometry()
      for (const part of parts) part.dispose()
      return new Mesh(geometry, material)
    },
  }
}

// --- Furniture, at the same places as in draft A ------------------------------------------

function furniture(to) {
  const plant = (x, y, size = 1) => {
    to.can(x, y, 0, 0.16 * size, 0.42 * size, '#d08a5b', 0.23 * size)
    const greens = ['#3f8f5f', '#58b27a', '#2f7a50', '#4fa56f', '#3a8a5b', '#58b27a', '#4fa56f']
    greens.forEach((green, i) => {
      const turn = new Matrix4().makeRotationY((i / greens.length) * Math.PI * 2)
      const lean = new Matrix4().makeRotationZ(i % 2 ? 0.75 : 0.38)
      const up = new Matrix4().makeTranslation(0, 0.5 * size, 0)
      const leaf = new ConeGeometry(0.11 * size, 1 * size, 6)
      to.add(leaf, green, to.move(x, y, 0.4 * size).multiply(turn).multiply(lean).multiply(up))
    })
  }
  const candle = (x, y, z, r, h, colour) => {
    to.can(x, y, z, r, h, colour)
    to.add(new ConeGeometry(0.045, 0.15, 8), '#f6a723', to.move(x, y, z + h + 0.1))
  }
  const cartons = (x, y) => {
    for (const [dx, dy, z, size] of [[0, 0, 0, 0.85], [0.95, 0.1, 0, 0.7], [0.12, 0.08, 0.66, 0.62]]) {
      to.box(x + dx, y + dy, z, size, size, size * 0.78, '#d5a873', 0.02)
      to.box(x + dx + size * 0.42, y + dy - 0.004, z, size * 0.16, size + 0.008, size * 0.78 + 0.006, '#f3dfb8', 0.01)
    }
  }
  const GOODS = ['#e9b384', '#f2d6a2', '#9cc5b0', '#d98f7a', '#c9b6df', '#f0e3cf', '#86b3cf']
  const shelf = (x, y, w) => {
    let pick = 0
    for (const z of [0.12, 0.78, 1.44]) {
      to.box(x, y, z, w, 0.5, 0.07, '#b08a5c')
      for (let place = x + 0.12; place < x + w - 0.3; place += 0.46) {
        const high = 0.26 + ((pick * 7) % 3) * 0.08
        if (pick % 4 !== 2) to.box(place, y + 0.1, z + 0.07, 0.34, 0.32, high, GOODS[(pick * 5 + Math.round(z * 10)) % GOODS.length])
        else to.can(place + 0.17, y + 0.26, z + 0.07, 0.13, 0.34, '#f5efe2')
        pick += 1
      }
    }
    for (const side of [x - 0.06, x + w - 0.02]) to.box(side, y, 0, 0.08, 0.52, 2.05, '#8f6d45')
  }
  const bench = (x, y, w) => {
    for (const side of [x + 0.05, x + w - 0.17]) to.box(side, y + 0.1, 0, 0.12, 0.7, 0.78, '#8f6d45')
    to.box(x, y, 0.78, w, 0.9, 0.09, '#c79c68')
    to.can(x + 0.5, y + 0.4, 0.87, 0.26, 0.36, '#9fb0b8')
    to.can(x + 0.5, y + 0.4, 1.2, 0.23, 0.04, '#f7e2b4')
    to.can(x + 1.2, y + 0.4, 0.87, 0.22, 0.3, '#9fb0b8')
    to.can(x + 1.2, y + 0.4, 1.14, 0.19, 0.04, '#eab8a6')
    const colours = ['#f7ead0', '#e8a48f', '#b8d8c4', '#f7ead0', '#cdb9e3']
    for (let i = 0, place = x + 1.75; place < x + w - 0.15; i += 1, place += 0.36) candle(place, y + 0.42, 0.87, 0.11, 0.26 + (i % 3) * 0.08, colours[i % 5])
  }
  const counter = (x, y, w, roof) => {
    to.box(x + 0.1, y + 0.5, 0, w - 0.2, 0.6, 0.85, '#eadbc0')
    to.box(x, y + 0.42, 0.85, w, 0.75, 0.07, '#b98d5b')
    for (let i = 0, place = x + 0.4; place < x + w - 0.2; i += 1, place += 0.5) candle(place, y + 0.78, 0.92, 0.12, 0.2 + (i % 2) * 0.12, ['#e8a48f', '#f7ead0', '#b8d8c4'][i % 3])
    if (!roof) return
    const stripes = Math.max(4, Math.round(w / 0.42))
    for (let i = 0; i < stripes; i += 1) to.box(x + (i * w) / stripes, y, 1.95, w / stripes, 1, 0.12, i % 2 ? '#ffffff' : '#2f9e77', 0.01)
    for (const side of [x + 0.05, x + w - 0.14]) to.box(side, y + 0.1, 0, 0.09, 0.09, 2, '#b98d5b')
  }
  const cabinet = (x, y, colour = '#b7c9bf') => {
    to.box(x, y, 0, 0.9, 0.6, 1.3, colour)
    for (const z of [0.06, 0.47, 0.88]) {
      to.box(x + 0.08, y + 0.58, z, 0.74, 0.04, 0.36, darker(colour, 0.3), 0.015)
      to.box(x + 0.34, y + 0.61, z + 0.19, 0.22, 0.03, 0.06, darker(colour, -0.35), 0.01)
    }
  }
  const safe = (x, y) => {
    to.box(x, y, 0, 1, 0.9, 1.2, '#5d6f7b', 0.06)
    to.box(x + 0.1, y + 0.88, 0.1, 0.8, 0.05, 1, '#6f828f')
    to.add(new TorusGeometry(0.17, 0.035, 8, 20), '#dfe7ea', to.move(x + 0.5, y + 0.95, 0.62))
    to.box(x + 0.15, y + 0.2, 1.2, 0.5, 0.4, 0.14, '#f4f1e6')
  }
  /** A board hangs on the wall, or stands on legs where the wall is glass. */
  const board = (wall, x, w, frame, ground, things) => {
    const y = wall < 0.01 ? 0.02 : wall + 0.35
    if (wall > 0.01) for (const leg of [x + 0.15, x + w - 0.2]) to.box(leg, y, 0, 0.05, 0.05, 1.1, '#9aaba1', 0.01)
    to.box(x, y, 1.05, w, 0.05, 1.15, frame, 0.02)
    to.box(x + 0.06, y + 0.04, 1.11, w - 0.12, 0.02, 1.03, ground, 0.005)
    for (const [dx, z, wide, high, colour] of things) to.box(x + dx, y + 0.05, z, wide, 0.025, high, colour, 0.005)
  }
  const sofa = (x, y) => {
    const c = '#3f8f74'
    to.box(x, y, 0.05, 2, 0.28, 0.82, c, 0.1)
    to.box(x, y + 0.2, 0.05, 2, 0.65, 0.38, darker(c, 0.1), 0.09)
    for (const side of [x - 0.14, x + 1.9]) to.box(side, y, 0.05, 0.24, 0.86, 0.56, c, 0.1)
    to.box(x + 0.25, y + 0.22, 0.42, 0.45, 0.16, 0.36, '#f2cf86', 0.07)
  }
  const tableRound = (x, y) => {
    to.can(x, y, 0, 0.1, 0.5, '#8f6d45')
    to.can(x, y, 0.5, 0.58, 0.07, '#d9b485')
    to.can(x - 0.15, y - 0.05, 0.57, 0.08, 0.12, '#ffffff')
  }
  return {
    leadership: (r) => (plant(r.x + 0.75, r.y + 0.8, 1.15), sofa(r.x + r.w - 2.9, r.y + 0.55), tableRound(r.x + r.w - 1.9, r.y + 2.2)),
    inventory: (r) => (shelf(r.x + 0.5, r.y + 0.12, r.w * 0.56), cartons(r.x + r.w - 2.35, r.y + 0.35)),
    procurement(r) {
      board(r.y, r.x + 0.8, 1.9, '#b98d5b', '#eaf3e6', [[0.1, 1.15, 0.7, 0.45, '#cfe3cf'], [1.1, 1.6, 0.7, 0.5, '#cfe0ee'], [0.3, 1.4, 0.1, 0.1, '#d9773f'], [0.8, 1.8, 0.1, 0.1, '#d9773f'], [1.2, 1.42, 0.1, 0.1, '#d9773f'], [1.6, 1.86, 0.1, 0.1, '#d9773f']])
      cartons(r.x + r.w - 2.5, r.y + 0.3)
      cabinet(r.x + r.w - 3.9, r.y + 0.12)
    },
    production: (r) => (bench(r.x + 0.6, r.y + 0.35, r.w * 0.62), plant(r.x + r.w - 0.7, r.y + 0.7, 0.9)),
    sales: (r) => (counter(r.x + 0.6, r.y + 0.12, Math.min(3.6, r.w * 0.5), r.y < 0.01), plant(r.x + r.w - 0.7, r.y + 0.7)),
    finance(r) {
      board(r.y, r.x + 0.7, 1.9, '#c6d2ca', '#ffffff', [0.3, 0.5, 0.42, 0.68, 0.82].map((high, i) => [0.22 + i * 0.32, 1.2, 0.2, high, i === 4 ? '#2f9e77' : '#b6dccb']))
      safe(r.x + r.w - 1.7, r.y + 0.2)
      cabinet(r.x + r.w - 2.95, r.y + 0.12)
    },
    service: (r) => (board(r.y, r.x + 0.7, 2.2, '#2c3b36', '#e9f4ef', [[0.2, 1.2, 0.7, 0.8, '#9fd3bd'], [1.05, 1.65, 0.95, 0.35, '#f0c9a5']]), cabinet(r.x + r.w - 2.4, r.y + 0.12, '#cdbfe0')),
    other: (r) => (board(r.y, r.x + 0.8, 0.95, '#ffffff', '#9cc5d8', [[0.2, 1.3, 0.55, 0.12, '#ffffff']]), cabinet(r.x + 2.3, r.y + 0.12, '#d8c7a6'), plant(r.x + r.w - 0.7, r.y + 0.7)),
  }
}

// --- A desk with somebody at it -----------------------------------------------------------

function figure(to, x, y, look) {
  // Everybody looks a little to the side, towards the one who looks at them
  const turned = to.move(x, y, 0).multiply(new Matrix4().makeRotationY(Math.PI / 5))
  const put = (geometry, colour, dx, high, dz, stretch = [1, 1, 1], tilt = 0) =>
    to.add(geometry, colour, turned.clone().multiply(new Matrix4().makeTranslation(dx, high, dz)).multiply(new Matrix4().makeRotationZ(tilt)).multiply(new Matrix4().makeScale(...stretch)))
  const ball = (r) => new SphereGeometry(r, 20, 14)
  const shadow = darker(look.shirt, -0.18)
  put(ball(0.36), look.shirt, 0, 0.72, 0, [1, 1.15, 0.82])
  for (const side of [-1, 1]) put(new CylinderGeometry(0.085, 0.085, 0.42, 10), look.kind === 'ai' ? shadow : look.skin, side * 0.36, 0.72, 0.14, [1, 1, 1], side * 0.3)
  if (look.kind !== 'ai') {
    put(new RoundedBoxGeometry(0.4, 0.46, 0.1, 1, 0.04), '#f2e3c6', 0, 0.68, 0.27)
    put(ball(0.31), look.skin, 0, 1.36, 0)
    put(new SphereGeometry(0.335, 20, 12, 0, Math.PI * 2, 0, Math.PI * 0.46), look.hair, 0, 1.39, -0.04)
    for (const side of [-1, 1]) put(ball(0.035), '#2a1d17', side * 0.11, 1.38, 0.295)
    put(new TorusGeometry(0.09, 0.016, 6, 14, Math.PI), '#2a1d17', 0, 1.29, 0.285, [1, -1, 1])
    return
  }
  put(new RoundedBoxGeometry(0.76, 0.66, 0.6, 4, 0.24), '#fbfdfb', 0, 1.4, 0)
  put(new RoundedBoxGeometry(0.56, 0.36, 0.1, 3, 0.05), '#16362b', 0, 1.4, 0.27)
  for (const side of [-1, 1]) put(ball(0.06), '#8df3c5', side * 0.125, 1.41, 0.315, [1, 1, 0.5])
  if (look.extra === 'star') {
    for (let i = 0; i < 5; i += 1) put(new ConeGeometry(0.065, 0.17, 4), '#f5b83d', Math.sin((i * Math.PI * 2) / 5) * 0.09, 1.93 + Math.cos((i * Math.PI * 2) / 5) * 0.09, 0, [1, 1, 0.5], (-i * Math.PI * 2) / 5)
    put(ball(0.085), '#f5b83d', 0, 1.93, 0, [1, 1, 0.5])
  } else if (look.extra === 'cap') {
    put(new SphereGeometry(0.4, 20, 10, 0, Math.PI * 2, 0, Math.PI / 2), look.shirt, 0, 1.58, 0, [1, 0.62, 0.84])
    put(new CylinderGeometry(0.22, 0.22, 0.04, 16), shadow, 0, 1.6, 0.36)
  } else {
    put(new CylinderGeometry(0.02, 0.02, 0.16, 6), '#b9c7bf', 0, 1.8, 0)
    put(ball(0.06), '#b9c7bf', 0, 1.91, 0)
  }
  if (look.extra === 'phones') {
    put(new TorusGeometry(0.4, 0.04, 8, 20, Math.PI), shadow, 0, 1.42, 0)
    for (const side of [-1, 1]) put(new CylinderGeometry(0.13, 0.13, 0.1, 14), look.shirt, side * 0.41, 1.4, 0, [1, 1, 1], Math.PI / 2)
  }
  if (look.extra === 'glasses') for (const side of [-1, 1]) put(new TorusGeometry(0.115, 0.02, 8, 18), '#f5b83d', side * 0.13, 1.41, 0.335)
  if (look.extra === 'tie') put(new ConeGeometry(0.07, 0.32, 4), '#f4f7f4', 0, 0.86, 0.29, [1, 1, 0.5])
}

function deskWith(to, { x, y }, look) {
  const top = 0.72
  to.box(x - 0.36, y - 1.08, 0.4, 0.72, 0.12, 0.8, '#5d6f68', 0.05)
  to.box(x - 0.33, y - 0.95, 0.38, 0.66, 0.6, 0.08, '#5d6f68', 0.03)
  to.can(x, y - 0.65, 0, 0.06, 0.38, '#46564f')
  figure(to, x, y - 0.6, look)
  for (const side of [x - 0.95, x + 0.85]) to.box(side, y - 0.08, 0, 0.1, 0.8, top, '#b08a5c')
  to.box(x - 1.02, y - 0.12, top, 2.04, 0.9, 0.07, '#dcb98a')
  to.box(x + 0.5, y + 0.16, top + 0.07, 0.34, 0.42, 0.015, '#ffffff', 0.005)
  to.box(x - 0.42, y + 0.1, top + 0.07, 0.76, 0.36, 0.03, '#2b3833', 0.01)
  to.add(new RoundedBoxGeometry(0.76, 0.48, 0.035, 1, 0.015), '#41514a', to.move(x - 0.04, y + 0.53, top + 0.31).multiply(new Matrix4().makeRotationX(0.28)))
  // The lamp
  to.can(x - 0.78, y + 0.05, top + 0.07, 0.11, 0.03, '#38463f')
  to.can(x - 0.78, y + 0.05, top + 0.07, 0.018, 0.46, '#38463f')
  to.add(new ConeGeometry(0.15, 0.2, 14), '#38463f', to.move(x - 0.68, y + 0.05, top + 0.56).multiply(new Matrix4().makeRotationZ(0.5)))
}

// --- Writing on floors, walls and the ground ----------------------------------------------

function writing(text, high, colour, opacity, sharpness) {
  const canvas = document.createElement('canvas')
  const size = 110
  const font = `700 ${size}px "Segoe UI", system-ui, sans-serif`
  let pen = canvas.getContext('2d')
  pen.font = font
  canvas.width = Math.ceil(pen.measureText(text).width) + 12
  canvas.height = size * 1.35
  pen = canvas.getContext('2d')
  pen.font = font
  pen.fillStyle = colour
  pen.textBaseline = 'middle'
  pen.fillText(text, 6, canvas.height / 2)
  const map = new CanvasTexture(canvas)
  map.colorSpace = SRGBColorSpace
  map.anisotropy = sharpness
  const wide = (high * canvas.width) / canvas.height
  const geometry = new PlaneGeometry(wide, high)
  geometry.translate(wide / 2, 0, 0)
  return new Mesh(geometry, new MeshBasicMaterial({ map, transparent: true, opacity, depthWrite: false }))
}

// --- All of it ----------------------------------------------------------------------------

export function create({ stage, plan, members, looks, company, onMove, onTap }) {
  const { width: w, depth: d } = plan
  const scene = new Scene()
  scene.background = new Color(GROUND)
  const renderer = new WebGLRenderer({ antialias: true, powerPreference: 'low-power' })
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.75))
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = PCFSoftShadowMap
  const canvas = renderer.domElement
  canvas.className = 'room-3d'
  canvas.setAttribute('aria-hidden', 'true')
  stage.prepend(canvas)
  const sharpness = Math.min(8, renderer.capabilities.getMaxAnisotropy())

  const solid = collector()
  const flat = collector()
  const glass = collector()
  flat.add(new PlaneGeometry(400, 400).rotateX(-Math.PI / 2), GROUND, flat.move(0, 0, -0.42))
  solid.box(-0.22, -0.22, -0.4, w + 0.22, d + 0.22, 0.39, '#cfdcd1', 0.02)
  const head = plan.rooms.find((room) => room.isHead)
  const door = head.x + head.w / 2
  flat.add(new PlaneGeometry(2.2, 40).rotateX(-Math.PI / 2), '#f1ead9', flat.move(door, d + 20, -0.39))

  const add = furniture(solid)
  const alerts = new Map()
  plan.rooms.forEach((room, index) => {
    const floor = floorOf(room.key, index)
    flat.add(new PlaneGeometry(room.w, room.d).rotateX(-Math.PI / 2), floor, flat.move(room.x + room.w / 2, room.y + room.d / 2, 0))
    for (let line = room.y + 1; line < room.y + room.d; line += 1) flat.add(new PlaneGeometry(room.w, 0.025).rotateX(-Math.PI / 2), darker(floor, -0.06), flat.move(room.x + room.w / 2, line, 0.003))
    if (room.isHead) {
      solid.box(door - 2.1, room.y + room.d * 0.62 - 1.55, 0, 4.2, 2.9, 0.025, '#2f8f70', 0.01)
      solid.box(door - 1.9, room.y + room.d * 0.62 - 1.36, 0.01, 3.8, 2.52, 0.025, '#3fa383', 0.01)
    }
    const name = writing(room.name, 0.78, darker(floor, -0.5), 0.75, sharpness)
    if (room.y < 0.01) name.position.set(room.x + 0.5, 2.42, 0.03)
    else {
      name.rotation.x = -Math.PI / 2
      name.position.set(room.x + 0.35, 0.02, room.y + room.d - 0.5)
    }
    scene.add(name)
    if (room.y > 0.01) {
      const gap = room.x + room.w * 0.5
      for (const [from, to] of [[room.x, gap - 0.8], [gap + 0.8, room.x + room.w]]) {
        glass.box(from, room.y - 0.02, 0, to - from, 0.04, GLASS, '#ffffff', 0.005)
        solid.box(from, room.y - 0.05, GLASS, to - from, 0.1, 0.07, '#ffffff', 0.02)
      }
    }
    if (room.x > 0.01) {
      glass.box(room.x - 0.02, room.y, 0, 0.04, room.d - 2, GLASS, '#ffffff', 0.005)
      solid.box(room.x - 0.05, room.y, GLASS, 0.1, room.d - 2, 0.07, '#ffffff', 0.02)
    }
    ;(add[room.key] ?? add.other)(room)
    for (const desk of room.desks) deskWith(solid, desk, looks[desk.memberId])
    // The frame on the floor that says: here somebody needs you
    const frame = new Group()
    const yellow = new MeshBasicMaterial({ color: '#f0ae2e' })
    for (const [x, y, wide, deep] of [[0.1, 0.1, room.w - 0.2, 0.14], [0.1, room.d - 0.24, room.w - 0.2, 0.14], [0.1, 0.1, 0.14, room.d - 0.2], [room.w - 0.24, 0.1, 0.14, room.d - 0.2]]) {
      const strip = new Mesh(new PlaneGeometry(wide, deep).rotateX(-Math.PI / 2), yellow)
      strip.position.set(room.x + x + wide / 2, 0.035, room.y + y + deep / 2)
      frame.add(strip)
    }
    frame.visible = false
    scene.add(frame)
    alerts.set(room.id, frame)
  })

  // Walls at the back and on the left, with windows
  solid.box(-0.22, -0.22, 0, w + 0.22, 0.22, WALL, '#fbfdfa', 0.02)
  solid.box(-0.22, -0.22, 0, 0.22, d + 0.22, WALL, '#f1f6f2', 0.02)
  for (const room of plan.rooms.filter((each) => each.x < 0.01)) {
    const count = Math.max(1, Math.floor(room.d / 3))
    for (let i = 0; i < count; i += 1) {
      const from = room.y + ((i + 0.5) * room.d) / count - 0.75
      solid.box(-0.02, from - 0.08, 0.92, 0.06, 1.66, 1.26, '#ffffff', 0.02)
      solid.box(0, from, 1, 0.06, 0.7, 1.1, '#bfe0ee', 0.01)
      solid.box(0, from + 0.8, 1, 0.06, 0.7, 1.1, '#bfe0ee', 0.01)
    }
  }
  const trees = [[-3, 2, 1.2], [-2.4, d * 0.6, 0.9], [2.5, -3, 1], [w * 0.55, -2.6, 1.25], [w + 3.6, -1.6, 1.1], [w + 5, d * 0.5, 1.35], [1.5, d + 4.5, 1.15], [-2.5, d + 2.6, 1], [w * 0.86, d + 4.2, 1.2]]
  for (const [x, y, size] of trees) {
    solid.can(x, y, -0.4, 0.1 * size, 0.9 * size, '#8a6847')
    solid.ball(x, y, 1.05 * size, 0.72 * size, '#74b486')
    solid.ball(x + 0.4 * size, y + 0.15, 0.8 * size, 0.5 * size, '#5f9f72')
    solid.ball(x - 0.25 * size, y + 0.1, 1.5 * size, 0.45 * size, '#8fc79c')
  }
  const name = writing(company, 1.7, '#ffffff', 0.85, sharpness)
  name.rotation.set(-Math.PI / 2, 0, Math.PI / 2)
  name.position.set(w + 1.5, -0.38, d - 0.6)
  scene.add(name)

  const paint = new MeshLambertMaterial({ vertexColors: true })
  const body = solid.mesh(paint)
  body.castShadow = true
  body.receiveShadow = true
  const floors = flat.mesh(paint)
  floors.receiveShadow = true
  const panes = glass.mesh(new MeshBasicMaterial({ vertexColors: true, transparent: true, opacity: 0.3, depthWrite: false, side: DoubleSide }))
  scene.add(body, floors, panes)

  // A lamp that is on: a light circle on the desk, no real light, that would be slow
  const lamps = new Map()
  const shine = new MeshBasicMaterial({ color: '#ffd977', transparent: true, opacity: 0.75, depthWrite: false })
  const bulb = new MeshBasicMaterial({ color: '#ffe9a8' })
  const desks = new Map(plan.rooms.flatMap((room) => room.desks.map((desk) => [desk.memberId, desk])))
  for (const [id, desk] of desks) {
    const lamp = new Group()
    const circle = new Mesh(new CylinderGeometry(0.34, 0.34, 0.004, 24), shine)
    circle.position.set(desk.x - 0.58, 0.81, desk.y + 0.14)
    const ball = new Mesh(new SphereGeometry(0.09, 12, 10), bulb)
    ball.position.set(desk.x - 0.64, 1.2, desk.y + 0.05)
    lamp.add(circle, ball)
    lamp.visible = false
    scene.add(lamp)
    lamps.set(id, lamp)
  }

  scene.add(new HemisphereLight('#ffffff', '#d8e2d2', 2.1))
  const sun = new DirectionalLight('#fff4df', 2)
  sun.position.set(-w * 0.35, 17, d * 1.15)
  sun.target.position.set(w / 2, 0, d / 2)
  sun.castShadow = true
  const reach = Math.hypot(w, d) * 0.62 + 4
  Object.assign(sun.shadow.camera, { left: -reach, right: reach, top: reach, bottom: -reach, near: 1, far: 80 })
  sun.shadow.mapSize.set(2048, 2048)
  sun.shadow.bias = -0.0006
  sun.shadow.normalBias = 0.03
  sun.shadow.radius = 3
  scene.add(sun, sun.target)
  // Nothing in the building moves, so its shadow is calculated only once
  renderer.shadowMap.autoUpdate = false
  renderer.shadowMap.needsUpdate = true

  // --- Looking at it
  const camera = new PerspectiveCamera(26, 1, 1, 400)
  const controls = new OrbitControls(camera, canvas)
  Object.assign(controls, { enableDamping: !calm.matches, dampingFactor: 0.12, zoomToCursor: true, rotateSpeed: 0.55, minPolarAngle: 0.3, maxPolarAngle: 1.28, minAzimuthAngle: -0.25, maxAzimuthAngle: Math.PI / 2 + 0.25 })
  const middle = new Vector3(w / 2, 0.5, d / 2)
  const size = { w: 1, h: 1 }
  let touched = false
  let gone = false
  let glide = null
  let frame = 0

  /** How far away the camera has to be so that every corner of the building is in the picture. */
  function away(direction) {
    const probe = camera.clone()
    const corners = [0, w].flatMap((x) => [0, d].flatMap((y) => [new Vector3(x, 0, y), new Vector3(x, x && y ? 0 : WALL, y)]))
    let near = 5
    let far = 250
    for (let i = 0; i < 18; i += 1) {
      const distance = (near + far) / 2
      probe.position.copy(middle).addScaledVector(direction, distance)
      probe.lookAt(middle)
      probe.updateMatrixWorld()
      const inside = corners.every((corner) => {
        const { x, y } = corner.clone().project(probe)
        return Math.abs(x) < 0.94 && Math.abs(y) < 0.92
      })
      if (inside) far = distance
      else near = distance
    }
    return far
  }
  const FIRST = new Vector3(0.62, 0.66, 0.78).normalize()
  function all() {
    const distance = away(FIRST)
    controls.maxDistance = distance * 1.25
    controls.minDistance = 6
    return { position: middle.clone().addScaledVector(FIRST, distance), target: middle.clone() }
  }
  function look({ position, target }, time = 620) {
    if (calm.matches || !time) {
      glide = null
      camera.position.copy(position)
      controls.target.copy(target)
    } else {
      glide = { began: performance.now(), time, from: camera.position.clone(), seen: controls.target.clone(), position, target }
    }
    wake()
  }

  function draw() {
    frame = 0
    if (gone) return
    if (glide) {
      const part = Math.min(1, (performance.now() - glide.began) / glide.time)
      const soft = 1 - Math.pow(1 - part, 3)
      camera.position.lerpVectors(glide.from, glide.position, soft)
      controls.target.lerpVectors(glide.seen, glide.target, soft)
      if (part === 1) glide = null
    }
    // True while it still glides on after the hand let go
    const moves = controls.update()
    camera.updateMatrixWorld()
    renderer.render(scene, camera)
    onMove()
    if (moves || glide) wake()
  }
  function wake() {
    if (!frame) frame = requestAnimationFrame(draw)
  }
  controls.addEventListener('change', wake)
  controls.addEventListener('start', () => {
    touched = true
    glide = null
  })

  const sizes = new ResizeObserver(() => {
    const box = stage.getBoundingClientRect()
    if (!box.width || !box.height) return
    size.w = box.width
    size.h = box.height
    renderer.setSize(size.w, size.h)
    camera.aspect = size.w / size.h
    camera.updateProjectionMatrix()
    if (!touched) look(all(), 0)
    wake()
  })
  sizes.observe(stage)

  let pressed = null
  const at = (event) => {
    const box = stage.getBoundingClientRect()
    return { x: event.clientX - box.left, y: event.clientY - box.top }
  }
  const down = (event) => (pressed = event.isPrimary ? at(event) : null)
  const up = (event) => {
    const point = at(event)
    if (pressed && Math.hypot(point.x - pressed.x, point.y - pressed.y) < 5) onTap(point)
    pressed = null
  }
  canvas.addEventListener('pointerdown', down)
  canvas.addEventListener('pointerup', up)

  const metre = () => size.h / (2 * Math.tan((camera.fov * Math.PI) / 360) * camera.position.distanceTo(controls.target))
  const screen = new Vector3()
  const spot = (x, y, z) => {
    screen.set(x, z, y).project(camera)
    return { x: ((screen.x + 1) / 2) * size.w, y: ((1 - screen.y) / 2) * size.h }
  }
  const deskSpot = (id) => (id === 'you' ? spot(door, d + 1.5, 0) : spot(desks.get(id).x, desks.get(id).y - 0.1, 0.95))
  const pan = (dx, dy) => {
    touched = true
    const side = new Vector3().setFromMatrixColumn(camera.matrix, 0)
    const front = new Vector3().crossVectors(new Vector3(0, 1, 0), side)
    const by = side.multiplyScalar(dx / metre()).addScaledVector(front, -dy / metre())
    look({ position: camera.position.clone().add(by), target: controls.target.clone().add(by) }, 200)
  }
  function zoomBy(factor) {
    touched = true
    const to = camera.position.clone().sub(controls.target)
    const long = Math.min(controls.maxDistance, Math.max(controls.minDistance, to.length() / factor))
    look({ position: controls.target.clone().add(to.setLength(long)), target: controls.target.clone() }, 280)
  }
  const showAll = () => {
    touched = false
    look(all())
  }
  function key(event) {
    if (event.target.closest('input, textarea, [data-still]')) return
    const by = { ArrowLeft: [-70, 0], ArrowRight: [70, 0], ArrowUp: [0, -70], ArrowDown: [0, 70] }[event.key]
    if (by) pan(...by)
    else if (event.key === '+' || event.key === '=') zoomBy(1.35)
    else if (event.key === '-') zoomBy(1 / 1.35)
    else if (event.key === '0') showAll()
    else return
    event.preventDefault()
  }
  stage.addEventListener('keydown', key)

  return {
    zoom: { zoomBy, showAll },
    pixelsPerMetre: metre,
    head: (id) => spot(desks.get(id).x, desks.get(id).y - 0.6, 2.1),
    desk: deskSpot,
    sign(id) {
      const room = plan.rooms.find((each) => each.id === id)
      return room.y < 0.01 ? spot(room.x + room.w * 0.55, 0, WALL + 0.45) : spot(room.x + room.w * 0.74, room.y + room.d - 0.35, 0)
    },
    goTo(id) {
      const { x, y } = desks.get(id)
      const target = new Vector3(x, 0.8, y)
      const to = camera.position.clone().sub(controls.target).setLength(13)
      touched = true
      look({ position: target.clone().add(to), target })
    },
    reveal(id) {
      const { x, y } = deskSpot(id)
      const edge = 130
      const dx = Math.min(x - edge, 0) + Math.max(x - size.w + edge, 0)
      const dy = Math.min(y - edge, 0) + Math.max(y - size.h + edge, 0)
      if (dx || dy) pan(dx, dy)
    },
    show(states, roomStates) {
      for (const [id, lamp] of lamps) lamp.visible = states[id] === 'working'
      for (const [id, alert] of alerts) alert.visible = roomStates[id] === 'waits_for_you'
      wake()
    },
    destroy() {
      gone = true
      cancelAnimationFrame(frame)
      sizes.disconnect()
      stage.removeEventListener('keydown', key)
      controls.dispose()
      scene.traverse((thing) => {
        thing.geometry?.dispose()
        thing.material?.map?.dispose()
        thing.material?.dispose()
      })
      renderer.dispose()
      renderer.forceContextLoss()
      canvas.remove()
    },
  }
}
