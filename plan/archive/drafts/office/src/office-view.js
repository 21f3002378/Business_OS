/**
 * What the three drafts share: name tags, signs of the rooms, lines between desks, notes that
 * fly, and the small card. The picture below it comes from draft A, B or C.
 */

import * as flat from './draw-flat.js'
import * as tilted from './draw-tilted.js'
import { boundsOf, bow, cardPlace, levelOf } from './office.js'
import { createZoom } from './zoom.js'

const calm = matchMedia('(prefers-reduced-motion: reduce)')

const SIGNS = {
  working: '<span class="dots"><i></i><i></i><i></i></span>',
  with_colleagues: '<svg viewBox="0 0 16 16"><path d="M4 2h8M4 14h8M5 2c0 4 6 4 6 6s-6 2-6 6M11 2c0 4-6 4-6 6s6 2 6 6" /></svg>',
  waits_for_you: '<svg viewBox="0 0 16 16"><path d="M8 3v6M8 12.500v.5" stroke-width="2.400"/></svg>',
}
/** For screen readers and lists: the state always has a word, never only a colour. */
export const WORDS = {
  working: 'Works',
  with_colleagues: 'Waits for a colleague',
  waits_for_you: 'Needs you',
  no_job: 'No work yet',
  free: 'Free',
  unknown: '',
}
export const signOfState = (state) => (SIGNS[state] ? `<span class="sign is-${state}" aria-hidden="true">${SIGNS[state]}</span>` : '')

/** One of the drawn offices. Both use the same zoom, only the drawing is different. */
function drawnScene({ stage, plan, looks, company, draw, bounds, onMove, onTap }) {
  const world = document.createElement('div')
  world.className = 'world'
  world.setAttribute('aria-hidden', 'true')
  const pad = 700
  world.innerHTML = `<svg width="${bounds.w + 2 * pad}" height="${bounds.h + 2 * pad}" viewBox="${bounds.x - pad} ${bounds.y - pad} ${bounds.w + 2 * pad} ${bounds.h + 2 * pad}" style="left:${bounds.x - pad}px;top:${bounds.y - pad}px">${draw.drawOffice(plan, looks, company)}</svg>`
  stage.prepend(world)
  const places = new Map([...world.querySelectorAll('[data-place]')].map((el) => [el.dataset.place, el]))
  const floors = new Map([...world.querySelectorAll('[data-floor]')].map((el) => [el.dataset.floor, el]))
  const zoom = createZoom({ stage, world, bounds, unit: draw.UNIT, onMove, onTap })
  const onScreen = ([x, y]) => ({ x: x * zoom.view.k + zoom.view.x, y: y * zoom.view.k + zoom.view.y })
  const desks = new Map(plan.rooms.flatMap((room) => room.desks.map((desk) => [desk.memberId, desk])))
  const rooms = new Map(plan.rooms.map((room) => [room.id, room]))
  return {
    zoom,
    pixelsPerMetre: () => draw.UNIT * zoom.view.k,
    head: (id) => onScreen(draw.headOf(desks.get(id))),
    desk: (id) => onScreen(id === 'you' ? draw.doorOf(plan) : draw.deskOf(desks.get(id))),
    sign: (id) => onScreen(draw.signOf(rooms.get(id))),
    goTo(id, share) {
      const [x, y] = draw.deskOf(desks.get(id))
      zoom.goTo({ x, y }, 0, share)
    },
    reveal(id) {
      const [x, y] = draw.deskOf(desks.get(id))
      zoom.reveal({ x, y }, 130)
    },
    show(states, roomStates) {
      for (const [id, el] of places) el.classList.toggle('is-on', states[id] === 'working')
      for (const [id, el] of floors) el.classList.toggle('is-alert', roomStates[id] === 'waits_for_you')
    },
    destroy() {
      zoom.destroy()
      world.remove()
    },
  }
}

/** Draft B is heavy, so it is only loaded when somebody wants to see it. */
function load3d() {
  if (window.Office3d) return Promise.resolve(window.Office3d)
  return new Promise((resolve, reject) => {
    const script = document.createElement('script')
    script.src = 'office-3d.js'
    script.onload = () => resolve(window.Office3d)
    script.onerror = () => reject(new Error('Draft B, the real 3D one, opens only from the files on the laptop.'))
    document.head.append(script)
  })
}

export async function openOffice({ stage, draft, plan, members, looks, company, onMember, onNothing }) {
  const layer = document.createElement('div')
  layer.className = 'layer'
  layer.innerHTML = `<svg class="lines" aria-hidden="true"><defs><marker id="tip" viewBox="0 0 8 8" refX="6" refY="4" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L8 4L0 8z"/></marker></defs><g></g></svg>
    <div class="signs"></div><div class="tags"></div><div class="notes" aria-hidden="true"></div><div class="card-spot" data-still></div>`
  stage.append(layer)
  const [lines, signs, tags, notes, spot] = layer.children
  const strokes = lines.querySelector('g')

  const tagOf = new Map()
  for (const member of members) {
    const tag = document.createElement('button')
    tag.className = 'tag'
    tag.type = 'button'
    tag.dataset.member = member.id
    tag.addEventListener('click', () => onMember(member.id))
    tags.append(tag)
    tagOf.set(member.id, tag)
  }
  const you = document.createElement('div')
  you.className = 'tag you'
  you.innerHTML = '<b>You</b>'
  tags.append(you)
  const signOf = new Map()
  for (const room of plan.rooms) {
    const sign = document.createElement('div')
    sign.className = 'room-sign'
    signs.append(sign)
    signOf.set(room.id, sign)
  }

  let pairs = []
  let card = null
  let scene = null
  const flying = new Set()
  const put = (el, { x, y }) => (el.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`)

  function place() {
    if (!scene) return
    // Written only when it changes: every writing makes the browser look at all styles again
    const level = levelOf(scene.pixelsPerMetre())
    const tiny = String(scene.pixelsPerMetre() < 20)
    if (stage.dataset.level !== level) stage.dataset.level = level
    if (stage.dataset.tiny !== tiny) stage.dataset.tiny = tiny
    for (const [id, tag] of tagOf) put(tag, scene.head(id))
    for (const [id, sign] of signOf) put(sign, scene.sign(id))
    put(you, scene.desk('you'))
    strokes.innerHTML = pairs
      .map(([from, to]) => {
        const a = scene.desk(from)
        const b = scene.desk(to)
        const top = bow(a, b)
        return `<path d="M${a.x} ${a.y}Q${top.x} ${top.y} ${b.x} ${b.y - 6}" marker-end="url(#tip)"/>`
      })
      .join('')
    placeCard()
  }

  function placeCard() {
    if (!card) return
    const frame = { w: stage.clientWidth, h: stage.clientHeight }
    const size = { w: card.el.offsetWidth, h: card.el.offsetHeight }
    const spotAt = cardPlace(scene.head(card.id), size, frame)
    put(card.el, spotAt)
  }

  function nearest(point) {
    const reach = Math.max(34, scene.pixelsPerMetre() * 1.1)
    let best = null
    for (const member of members) {
      const desk = scene.desk(member.id)
      const head = scene.head(member.id)
      const far = Math.min(
        Math.hypot(point.x - desk.x, point.y - desk.y),
        Math.hypot(point.x - head.x, point.y - head.y - 22),
      )
      if (far < reach && (!best || far < best.far)) best = { id: member.id, far }
    }
    return best?.id ?? null
  }
  const onTap = (point) => {
    const id = nearest(point)
    if (id) onMember(id)
    else onNothing()
  }

  if (draft === 'b') {
    const office = await load3d()
    scene = office.create({ stage, plan, members, looks, company, onMove: place, onTap })
  } else {
    const draw = draft === 'a' ? tilted : flat
    const bounds = draft === 'a' ? boundsOf(plan) : flat.boundsOfFlat(plan)
    // The first measuring happens before there is a scene; place() waits for it
    scene = drawnScene({ stage, plan, looks, company, draw, bounds, onMove: place, onTap })
  }
  requestAnimationFrame(place)

  return {
    /** What everybody does now. */
    show({ states, says, rooms, numbers, linked }) {
      for (const member of members) {
        const tag = tagOf.get(member.id)
        const state = states[member.id]
        const say = says[member.id] ?? ''
        tag.className = `tag is-${state}${member.kind === 'human' ? ' is-person' : ''}`
        tag.setAttribute('aria-label', `${member.name}, ${member.title}${member.kind === 'ai' ? ', AI employee' : ', person'}. ${say || WORDS[state]}`.trim())
        tag.innerHTML = `<span class="who">${signOfState(state)}<b>${member.name}</b>${member.kind === 'ai' ? '<i>AI</i>' : '<i class="human">Person</i>'}</span>${say ? `<span class="say">${say}</span>` : ''}`
      }
      for (const room of plan.rooms) {
        const number = numbers[room.id]
        const sign = signOf.get(room.id)
        sign.className = `room-sign is-${rooms[room.id]}${number?.urgent ? ' is-urgent' : ''}`
        sign.innerHTML = `<b class="far-name">${signOfState(rooms[room.id])}${room.name}</b>${number ? `<span><b>${number.value}</b> ${number.label}</span>` : ''}`
      }
      you.classList.toggle('is-waits_for_you', Object.values(states).includes('waits_for_you'))
      pairs = linked
      scene.show(states, rooms)
      place()
    },

    /** A note goes from desk to desk, once, because something really was handed over. */
    fly(from, to) {
      if (calm.matches) return Promise.resolve()
      return new Promise((done) => {
        const note = document.createElement('div')
        note.className = 'note'
        note.innerHTML = '<svg viewBox="0 0 24 18"><path d="M1 1h16l6 6v10H1z"/><path d="M17 1v6h6M5 8h8M5 12h12"/></svg>'
        notes.append(note)
        const began = performance.now()
        flying.add(note)
        const step = (now) => {
          const part = Math.min(1, (now - began) / 1050)
          const soft = part < 0.5 ? 2 * part * part : 1 - Math.pow(-2 * part + 2, 2) / 2
          const a = scene.desk(from)
          const b = scene.desk(to)
          const top = bow(a, b)
          const mix = (p, c, q) => (1 - soft) ** 2 * p + 2 * (1 - soft) * soft * c + soft ** 2 * q
          note.style.transform = `translate(${mix(a.x, top.x, b.x)}px, ${mix(a.y, top.y, b.y)}px) rotate(${Math.sin(part * Math.PI * 2) * 9}deg)`
          if (part < 1 && flying.has(note)) return void requestAnimationFrame(step)
          flying.delete(note)
          note.remove()
          done()
        }
        requestAnimationFrame(step)
      })
    },

    openCard(id, html) {
      spot.innerHTML = html
      card = { id, el: spot.firstElementChild }
      for (const [other, tag] of tagOf) tag.classList.toggle('is-chosen', other === id)
      placeCard()
      return card.el
    },
    closeCard() {
      spot.innerHTML = ''
      card = null
      for (const tag of tagOf.values()) tag.classList.remove('is-chosen')
    },
    focusTag: (id) => tagOf.get(id)?.focus(),
    reveal: (id) => scene.reveal(id),
    goTo: (id, share) => scene.goTo(id, share),
    zoomBy: (factor) => scene.zoom.zoomBy(factor),
    showAll: () => scene.zoom.showAll(),
    destroy() {
      flying.clear()
      scene.destroy()
      layer.remove()
    },
  }
}
