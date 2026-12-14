/** The pages around the office. Plain JavaScript, only for looking: nothing here goes into the app. */

import { COMPANY, DEPARTMENTS, MEMBERS, NUMBERS, OLDER, READY, SENTENCE, UNDERSTOOD, WALLET, restock } from './content.js'
import { layoutRooms, roomState } from './office.js'
import { openOffice, signOfState, WORDS } from './office-view.js'
import { lookOf, portrait } from './people.js'

const $ = (selector, root = document) => root.querySelector(selector)
const app = $('#app')
const pageBox = $('#page')
const sideBox = $('#side')
const sheetBox = $('#sheet')
const calm = matchMedia('(prefers-reduced-motion: reduce)')
const sleep = (time) => new Promise((done) => setTimeout(done, time))

const state = {
  draft: 'a', device: 'laptop', size: 'laptop', page: 'office', view: null,
  member: null, side: null, tab: 'work', panelShut: false,
  decisions: [], step: 0, playing: !calm.matches,
  talk: [], looking: null, draftText: '', card: null, undone: false,
  control: 'company', crowd: false,
}
let steps = restock([])
let office = null
let timer = 0
let token = 0

let members = MEMBERS
let departments = DEPARTMENTS
const byId = (id) => members.find((member) => member.id === id)
const looks = {}
const face = (id, size) => (id ? portrait(looks[id], size) : `<span class="you-face" style="--s:${size}px">You</span>`)
const nameOf = (id) => (id ? byId(id).name : 'You')
const isPhone = () => state.size === 'phone'

/** For measuring: an office with more people than the sample has. */
function makeCrowd(count) {
  const more = ['marketing', 'customer_support', 'service', 'delivery', 'people', 'compliance']
  const names = { marketing: 'Marketing', customer_support: 'Customers', service: 'Projects', delivery: 'Delivery', people: 'People', compliance: 'Rules' }
  departments = [...DEPARTMENTS, ...(count > 12 ? more : []).map((key) => ({ id: key, key, name: names[key] }))]
  members = [...MEMBERS]
  for (let i = members.length; i < count; i += 1) {
    const at = departments[1 + (i % (departments.length - 1))]
    members.push({ id: `m${i}`, name: `Person ${i + 1}`, title: at.name, kind: i % 4 === 3 ? 'human' : 'ai', departmentId: at.id, managerId: 'aditi', next: 'Monday, 9:00', does: [], never: [], trust: '', done: 0, right: 0 })
  }
  state.crowd = true
}

function prepareLooks() {
  members.forEach((member, index) => (looks[member.id] = lookOf({ managerId: null, ...member, managerId: member.managerId ?? null }, index)))
}

// --- What everybody does now --------------------------------------------------------------

const now = () => steps[state.step]
function stateOf(id) {
  const member = byId(id)
  return now().states[id]?.[0] ?? (member.noJob ? 'no_job' : member.kind === 'human' ? 'unknown' : 'free')
}
const sayOf = (id) => now().states[id]?.[1] ?? ''
const said = () => steps.slice(0, state.step + 1).flatMap((step) => step.lines)
const request = () => (now().ask ? now().ask : null)
const ordered = () => steps.slice(0, state.step + 1).find((step) => step.ordered)?.ordered
const askedBy = (id) => now().pairs?.find(([, to]) => to === id)?.[0]
const waitsFor = (id) => now().pairs?.find(([from]) => from === id)?.[1]

function numbers() {
  const found = { ...NUMBERS }
  if (ordered()) {
    found.procurement = { value: '3', label: 'orders on the way' }
    found.inventory = { value: '6 days', label: 'of wax, more is coming' }
  }
  if (request()) found.leadership = { value: '1 request', label: 'waits for you', urgent: true }
  return found
}
function allStates() {
  const states = Object.fromEntries(members.map((member) => [member.id, stateOf(member.id)]))
  const rooms = Object.fromEntries(
    departments.map((room) => [room.id, roomState(members.filter((each) => each.departmentId === room.id).map((each) => states[each.id]))]),
  )
  return { states, rooms, says: Object.fromEntries(members.map((each) => [each.id, sayOf(each.id)])), numbers: numbers(), linked: now().pairs ?? [] }
}

// --- Playing the restock ------------------------------------------------------------------

async function goStep(next, { fly = true } = {}) {
  clearTimeout(timer)
  const mine = ++token
  state.step = Math.max(0, Math.min(next, steps.length - 1))
  const flights = now().fly ?? []
  if (fly && office && state.page === 'office' && roomsShown()) {
    for (const [from, to] of flights) {
      await office.fly(from, to)
      if (mine !== token) return
    }
  }
  refresh()
  if (state.playing && now().time !== 0 && state.step < steps.length - 1) {
    timer = setTimeout(() => goStep(state.step + 1), now().time ?? 1600)
  } else if (state.step === steps.length - 1) {
    state.playing = false
    drawStrip()
  }
}
function play() {
  if (state.step === steps.length - 1 && now().end) restart()
  state.playing = true
  drawStrip()
  if (!request()) goStep(state.step + 1)
}
function restart() {
  state.decisions = []
  steps = restock([])
  state.step = 0
}
function startRestock() {
  restart()
  state.playing = true
  openPage('office')
  goStep(1)
}
function decide(decision) {
  if (!request()) return
  state.decisions = [...state.decisions, decision]
  steps = restock(state.decisions)
  state.playing = true
  goStep(state.step + 1)
}

// --- The frame ----------------------------------------------------------------------------

const ICONS = {
  home: '<path d="M4 11l8-7 8 7v9h-5v-6H9v6H4z"/>',
  office: '<path d="M12 3l9 5-9 5-9-5zM3 8v8l9 5 9-5V8M12 13v8"/>',
  money: '<path d="M4 6h16v12H4zM4 10h16"/><circle cx="16" cy="14.500" r="1"/>',
  stock: '<path d="M4 8l8-4 8 4v8l-8 4-8-4zM4 8l8 4 8-4M12 12v8"/>',
  control: '<path d="M4 7h10M18 7h2M4 17h2M10 17h10M4 12h4M12 12h8"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/><circle cx="10" cy="12" r="2"/>',
  menu: '<path d="M4 7h16M4 12h16M4 17h16"/>',
  coin: '<circle cx="12" cy="12" r="8"/><path d="M9.500 9h5M9.500 12h5M9.500 9c4 0 4 5 0 5l4 3"/>',
  close: '<path d="M6 6l12 12M18 6L6 18"/>',
  play: '<path d="M8 5l11 7-11 7z" fill="currentColor"/>',
  pause: '<path d="M8 5v14M16 5v14" stroke-width="3"/>',
  back: '<path d="M15 5l-7 7 7 7"/>', next: '<path d="M9 5l7 7-7 7"/>', again: '<path d="M5 12a7 7 0 1 0 2-5M5 4v4h4"/>',
  plus: '<path d="M12 5v14M5 12h14"/>', minus: '<path d="M5 12h14"/>', all: '<path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/>',
  send: '<path d="M4 12l16-8-6 16-3-7z"/>', mic: '<path d="M12 4a3 3 0 0 1 3 3v4a3 3 0 0 1-6 0V7a3 3 0 0 1 3-3zM6 11a6 6 0 0 0 12 0M12 17v3"/>',
  check: '<path d="M5 12.500l4.500 4.500L19 7.500"/>', chat: '<path d="M4 5h16v11H10l-4 4v-4H4z"/>',
}
const icon = (name) => `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true">${ICONS[name]}</svg>`

const PAGES = [['home', 'Home'], ['office', 'Office'], ['money', 'Money'], ['stock', 'Stock'], ['control', 'Control']]
const waiting = () => (request() ? 1 : 0)
const badge = () => (waiting() ? '<span class="badge" aria-label="1 request waits for you">1</span>' : '')

function drawFrame() {
  $('#top').innerHTML = `
    <button class="company" data-do="account" aria-label="Change the company">
      <span class="logo">S</span><span><b>${COMPANY}</b><small>Sample company</small></span></button>
    <nav aria-label="Pages">${PAGES.map(([key, name]) => `<button data-page="${key}" ${state.page === key ? 'aria-current="page"' : ''}>${icon(key)}${name}${key === 'home' ? badge() : ''}</button>`).join('')}</nav>
    <button class="credits" data-page="wallet" aria-label="82 credits left">${icon('coin')}<b>82</b> credits</button>
    <button class="me" data-do="account" aria-label="Your account">M</button>`
  $('#bottom').innerHTML = [['home', 'Home'], ['office', 'Office'], ['talk', 'Aditi'], ['money', 'Money'], ['menu', 'Menu']]
    .map(([key, name]) => {
      const here = key === 'talk' ? state.side?.kind === 'talk' : state.page === key && state.side?.kind !== 'talk'
      return key === 'talk'
        ? `<button class="ask" data-do="talk" ${here ? 'aria-current="page"' : ''}>${face('aditi', 46)}<span>${name}</span></button>`
        : `<button data-page="${key}" ${here ? 'aria-current="page"' : ''}>${icon(key)}<span>${name}</span>${key === 'home' ? badge() : ''}</button>`
    })
    .join('')
  $('#ask').innerHTML = `${face('aditi', 44)}<span>Ask Aditi</span>`
  $('#ask').hidden = state.side?.kind === 'talk' || isPhone()
}

function openPage(page) {
  closeCard()
  if (isPhone()) state.side = null
  if (state.page !== page || !pageBox.innerHTML) {
    state.page = page
    drawPage()
  }
  drawFrame()
  drawSide()
}

const roomsShown = () => (state.view ?? (isPhone() ? 'list' : 'rooms')) === 'rooms'

async function drawPage() {
  office?.destroy()
  office = null
  app.dataset.page = state.page
  const pages = { home: homePage, office: officePage, money: () => samePage('Money', 'Cash, what is promised, open bills and all entries.'), stock: () => samePage('Stock', 'Goods, how long they last, and every movement.'), control: controlPage, wallet: walletPage, menu: menuPage }
  pageBox.innerHTML = pages[state.page]()
  if (state.page !== 'office') return
  drawStrip()
  if (!roomsShown()) return
  const stage = $('.stage', pageBox)
  const mine = {}
  drawPage.latest = mine
  const made = await openOffice({
    stage, draft: state.draft, plan: layoutRooms(departments, members), members, looks, company: COMPANY,
    onMember: choose, onNothing: closeCard,
  }).catch((error) => {
    stage.innerHTML = `<p class="sorry">${error.message}</p>`
    return null
  })
  if (drawPage.latest !== mine || state.page !== 'office') return made?.destroy()
  office = made
  window.draft.office = office
  office?.show(allStates())
  if (state.member) showCard()
}

/** Something changed: everything that shows it is drawn again, the office itself stays. */
function refresh() {
  office?.show(allStates())
  drawFrame()
  drawStrip()
  if (state.page === 'home') keepTyping(() => (pageBox.innerHTML = homePage()))
  if (state.page === 'office' && !roomsShown()) $('.office-body', pageBox).innerHTML = state.view === 'chart' ? chartView() : listView()
  if (state.member) showCard()
  if (state.side?.kind !== 'talk') drawSide()
}
function keepTyping(draw) {
  const had = document.activeElement?.id === 'say-home'
  draw()
  if (had) $('#say-home')?.focus()
}

// --- Home ---------------------------------------------------------------------------------

const box = (id) => `
  <form class="say" data-say="${id}"><label class="hidden" for="say-${id}">Ask Aditi, or write down what happened</label>
    <input id="say-${id}" autocomplete="off" placeholder="Ask Aditi, or write down what happened"/>
    <button type="button" class="round" aria-label="Speak" title="In the app you can speak here">${icon('mic')}</button>
    <button class="round go" aria-label="Send">${icon('send')}</button></form>`

const decideButtons = () => `<div class="buttons"><button class="main" data-decide="yes">Yes, order it</button><button data-decide="change">Change</button><button data-decide="no">No</button></div>`

function needsYou() {
  const ask = request()
  if (!ask) {
    const done = now().end ? ` <b>${now().lines.at(-1).text}</b>` : ''
    return `<section class="calm">${icon('check')}<p>Nothing needs you now.${done}</p></section>`
  }
  return `<section class="needs"><h2>Needs you</h2>
    <article>${face('aditi', 52)}<div><h3>Order ${ask.kilos} kg of soy wax for ${ask.amount}</h3>
      <p>From Saat Rang Wax Traders. The wax lasts 6 days, the new one arrives in 5.</p>
      <p class="after"><span>After this you have</span><b>${ask.left}</b><span>free to spend</span></p>
      ${decideButtons()}<button class="link" data-do="conversation" data-id="now">How did they come to this?</button></div></article></section>`
}

function homePage() {
  const bars = [['Rose jar', 64, 42], ['Jasmine jar', 41, 44], ['Tea lights', 38, 30], ['Plain pillar', 3, 9]]
  const team = ['aditi', 'isha', 'rohan', 'ravi']
  return `<div class="home">
    ${box('home')}
    <p class="try">Try: <button data-ask="next">What should I do next?</button><button data-write>${SENTENCE}</button></p>
    ${needsYou()}
    <section class="calm soft">${icon('check')}<p>Done without asking you: <b>Rohan wrote 2 reminders</b> on Thursday. <button class="link" data-do="conversation" data-id="reminders">See it</button></p></section>
    <div class="two">
      <section class="brief"><h2>Aditi's morning brief</h2><p class="big">Soy wax will be the first thing to run out. Everything else is enough for 12 days.</p><p>Two customers are late with ₹6,200. The texts for them are ready.</p><small>Today, 8:00</small></section>
      <section class="figures"><h2>Your numbers</h2><dl>
        <div><dt>Free money</dt><dd>${ordered() ? ordered().left : '₹1,58,000'}</dd></div><div><dt>Wax lasts</dt><dd class="warn">6 days</dd></div>
        <div><dt>Not paid yet</dt><dd>₹18,400</dd></div><div><dt>Orders this week</dt><dd>12</dd></div></dl></section>
    </div>
    <div class="two">
      <section class="goes"><h2>How it goes</h2><p>Sold in 30 days, and in the 30 days before</p>${bars.map(([name, is, was]) => `<div class="bar"><span>${name}</span><i><b style="width:${(is / 64) * 100}%"></b><em style="left:${(was / 64) * 100}%"></em></i><strong>${is}</strong></div>`).join('')}</section>
      <section class="team"><h2>Team today</h2><ul>${team.map((id) => `<li><button data-member="${id}">${face(id, 38)}<span><b>${byId(id).name}</b><small>${sayOf(id) || (byId(id).kind === 'human' ? 'Says: started 40 rose candles' : byId(id).next)}</small></span>${signOfState(stateOf(id))}</button></li>`).join('')}</ul>
        <button class="link" data-page="office">See everybody in the office</button></section>
    </div></div>`
}

// --- The office ---------------------------------------------------------------------------

function officePage() {
  const view = state.view ?? (isPhone() ? 'list' : 'rooms')
  const switchTo = [['rooms', 'Rooms'], ['chart', 'Chart'], ['list', 'List']]
    .map(([key, name]) => `<button data-view="${key}" aria-pressed="${view === key}">${name}</button>`).join('')
  const tools = view === 'rooms'
    ? `<div class="zoom" data-still><button data-zoom="in" aria-label="Nearer">${icon('plus')}</button><button data-zoom="out" aria-label="Further away">${icon('minus')}</button><button data-zoom="all" aria-label="See everything">${icon('all')}</button></div>` : ''
  return `<div class="office is-${view}">
    <div class="views" role="group" aria-label="How to show the office" data-still>${switchTo}</div>
    ${view === 'rooms' ? `<section class="stage" tabindex="0" aria-label="The office. Arrows move it, plus and minus zoom, 0 shows everything."></section>${tools}` : `<div class="office-body">${view === 'chart' ? chartView() : listView()}</div>`}
    <div class="strip" id="strip" data-still></div></div>`
}

function drawStrip() {
  const strip = $('#strip')
  if (!strip) return
  const ask = request()
  const button = (what, name, label) => `<button class="round" data-do="${what}" aria-label="${label}">${icon(name)}</button>`
  const moving = state.playing && state.step > 0 && !now().end && !ask
  strip.className = `strip${ask ? ' is-asking' : ''}`
  strip.innerHTML = `
    <div class="plays">${button('step-back', 'back', 'One step back')}${now().end ? button('play', 'again', 'Play again') : moving ? button('pause', 'pause', 'Stop here') : button('play', 'play', 'Play a restock')}${button('step-on', 'next', 'One step on')}</div>
    <div class="told" aria-live="polite"><b>${state.step ? 'Restock' : 'Play a restock'}</b><span>${now().say}</span>
      <div class="steps" aria-hidden="true">${steps.map((_, i) => `<i class="${i <= state.step ? 'on' : ''}"></i>`).join('')}</div></div>
    ${ask ? decideButtons() : state.step ? `<button class="link" data-do="conversation" data-id="now">${icon('chat')}Conversation</button>` : ''}`
}

function listView() {
  return departments.map((room) => {
    const people = members.filter((member) => member.departmentId === room.id)
    const number = numbers()[room.id]
    return `<section class="room-list"><header><h2>${room.name}</h2>${number ? `<p class="${number.urgent ? 'warn' : ''}"><b>${number.value}</b> ${number.label}</p>` : ''}</header>
      <ul>${people.map((member) => `<li><button data-member="${member.id}" class="is-${stateOf(member.id)}">${face(member.id, 46)}<span><b>${member.name}</b>${member.kind === 'ai' ? '<i>AI</i>' : '<i class="human">Person</i>'}<small>${sayOf(member.id) || (member.kind === 'human' ? 'Says: started 40 rose candles' : member.next)}</small></span><em>${signOfState(stateOf(member.id))}${WORDS[stateOf(member.id)]}</em></button></li>`).join('') || '<li class="empty">Nobody works here yet. You do this now.</li>'}</ul></section>`
  }).join('')
}

function chartView() {
  const card = (member) => `<button data-member="${member.id}" class="is-${stateOf(member.id)}">${face(member.id, 42)}<b>${member.name}</b><small>${member.title}</small><span>${sayOf(member.id) || WORDS[stateOf(member.id)] || 'Started 40 candles'}</span></button>`
  return `<div class="chart"><div>${card(byId('aditi'))}</div><div class="below">${members.filter((member) => member.managerId).map(card).join('')}</div><p>This view stays as it is today: who reports to whom.</p></div>`
}

// --- One employee: the small card and the panel -------------------------------------------

function choose(id) {
  state.member = id
  if (isPhone()) {
    showCard()
    return
  }
  if (!state.panelShut || state.side) state.side = { kind: 'member', id }
  drawSide()
  if (office) {
    showCard()
    // The panel makes the office narrower, so look where the desk is afterwards
    setTimeout(() => office?.reveal(id), 60)
  }
}

function cardHtml(id) {
  const member = byId(id)
  const is = stateOf(id)
  const row = (name, text) => (text ? `<dt>${name}</dt><dd>${text}</dd>` : '')
  const person = member.kind === 'human'
  const asked = is === 'free' || is === 'no_job' || person ? '' : id === 'aditi' ? 'You' : nameOf(askedBy(id) ?? 'aditi')
  const waits = is === 'waits_for_you' ? 'Your yes' : waitsFor(id) ? nameOf(waitsFor(id)) : ''
  const talk = is !== 'free' && is !== 'no_job' ? 'now' : id === 'rohan' ? 'reminders' : 'december'
  return `<div class="card is-${is}" role="dialog" aria-label="${member.name}">
    <button class="x" data-do="close-card" aria-label="Close">${icon('close')}</button>
    <header>${face(id, 52)}<div><b>${member.name}</b> ${person ? '<i class="human">Person</i>' : '<i>AI</i>'}<small>${member.title}</small></div></header>
    <p class="now">${signOfState(is)}<span>${person ? 'Says: started 40 rose candles' : sayOf(id) ? sayOf(id)[0].toUpperCase() + sayOf(id).slice(1) : WORDS[is]}</span></p>
    <dl>${row('Asked by', person ? 'You' : asked)}${row('Waits for', waits)}${row('Finished last', member.last && `${member.last.title}, ${member.last.when}`)}${row('Comes next', person ? 'Clean the melting pots, until Saturday' : member.next)}</dl>
    ${person ? '<p class="hint">The app only knows what Ravi has told it.</p>' : ''}
    ${is === 'waits_for_you' ? decideButtons() : `<footer>${person ? '<button data-do="more">Give work</button>' : member.noJob ? '<button data-do="soon">Give Kabir a job</button>' : `<button data-do="conversation" data-id="${talk}">${icon('chat')}Show the conversation</button>`}<button data-do="more">More</button></footer>`}</div>`
}

function showCard() {
  const id = state.member
  if (!id) return
  if (isPhone()) {
    sheetBox.innerHTML = `<div class="shade" data-do="close-card"></div>${cardHtml(id)}`
    return
  }
  office?.openCard(id, cardHtml(id))
}
function closeCard() {
  const before = state.member
  state.member = null
  sheetBox.innerHTML = ''
  office?.closeCard()
  return before
}

function memberPanel(id) {
  const member = byId(id)
  const person = member.kind === 'human'
  const is = stateOf(id)
  const tab = (key, name) => `<button role="tab" aria-selected="${state.tab === key}" data-tab="${key}">${name}</button>`
  const talks = OLDER.filter((talk) => talk.who.includes(id))
  const live = state.step > 0 && said().some((each) => each.from === id || each.to === id)
  const work = person
    ? `<h3>Work that is open</h3><ul class="pieces">${member.work.map((piece) => `<li><b>${piece.title}</b><small>Until ${piece.until}</small><em>${piece.state}</em></li>`).join('')}</ul>
       <button class="main" data-do="soon">Give Ravi work</button><p class="hint">The app only knows what Ravi has told it. Ravi sees this list on the phone, without any amounts.</p>`
    : `<p class="now is-${is}">${signOfState(is)}<span>${sayOf(id) ? sayOf(id)[0].toUpperCase() + sayOf(id).slice(1) : WORDS[is]}</span></p>
       ${id === 'aditi' ? '<h3>Ask for work</h3><div class="stack"><button data-do="restock">Prepare a restock<small>10 credits</small></button><button data-do="soon">Money report<small>2 credits</small></button><button data-do="soon">Hire somebody<small>5 credits</small></button></div>' : `<p class="hint">${member.name} gets work from Aditi. <button class="link" data-do="talk">Ask Aditi</button></p>`}
       <h3>Recent work</h3><ul class="pieces">${live ? `<li><button data-do="conversation" data-id="now"><b>Restock</b><small>Today, 10:02</small><em>${now().end ? now().lines.at(-1).text : 'Goes on now'}</em></button></li>` : ''}${talks.map((talk) => `<li><button data-do="conversation" data-id="${talk.id}"><b>${talk.title}</b><small>${talk.when}</small><em>${talk.lines.filter((each) => each.from === id).at(-1)?.text ?? ''}</em></button></li>`).join('') || (live ? '' : '<li class="empty">Nothing yet.</li>')}</ul>
       <h3>When I work</h3><p>${member.next}</p>`
  const job = person
    ? `<h3>Skills</h3><p class="chips"><span>Pouring</span><span>Packing</span><span>Colours</span></p><h3>Reports to</h3><p>Aditi, CEO</p><h3>Login</h3><p>Has none yet. <button class="link" data-do="soon">Make a link to invite Ravi</button></p>`
    : `<p>${member.mission}</p>${member.does.length ? `<h3>What I do</h3><ul class="plain">${member.does.map((each) => `<li>${each}</li>`).join('')}</ul><h3>What I never do</h3><ul class="plain no">${member.never.map((each) => `<li>${each}</li>`).join('')}</ul><h3>How free</h3><p class="trust">${member.trust} <button class="link" data-do="soon">Change</button></p><h3>How good</h3><p>${member.right} of ${member.done} pieces of work were right.</p>` : ''}`
  return `<header class="who">${face(id, 60)}<div><h2>${member.name}</h2><p>${member.title} ${person ? '<i class="human">Person</i>' : '<i>AI employee</i>'}</p></div>${shut()}</header>
    <div class="tabs" role="tablist">${tab('work', 'Work')}${tab('job', 'Job')}</div><div class="body">${state.tab === 'work' ? work : job}</div>`
}
const shut = () => `<button class="x" data-do="close-side" aria-label="Close">${icon('close')}</button>`

// --- The conversation ---------------------------------------------------------------------

function conversationPanel(id) {
  const older = OLDER.find((talk) => talk.id === id)
  const lines = older ? older.lines : said()
  const running = !older && !now().end
  const bubble = (each, index) => {
    if (each.kind === 'started') return `<li class="start"><span>${each.clock ? `Started by itself: ${each.text}` : each.text}</span></li>`
    const mine = each.from === null
    const before = lines[index - 1]
    const same = before && before.from === each.from && before.kind !== 'started'
    return `<li class="${mine ? 'mine' : ''} ${each.kind ?? ''}">${mine ? '' : face(each.from, 36)}<div>${same ? '' : `<small><b>${nameOf(each.from)}</b> to ${each.to ? nameOf(each.to) : mine ? 'Aditi' : 'you'} <time>${each.at}</time></small>`}<p>${each.text}</p></div></li>`
  }
  const wait = Object.entries(now().states).find(([, [is]]) => is === 'working')
  return `<header class="who plainly"><div><h2>${older?.title ?? 'Restock'}</h2><p>${older?.when ?? 'Today, 10:02'}</p></div>${shut()}</header>
    <p class="note-line">The answers are word for word. The questions are fixed sentences of the app.</p>
    <ol class="talk" data-scrolls>${lines.map(bubble).join('') || '<li class="start"><span>Nothing was said yet. Play a restock first.</span></li>'}${running && wait && lines.length ? `<li class="typing">${face(wait[0], 36)}<div><p>${signOfState('working')} ${wait[1][1]}</p></div></li>` : ''}</ol>
    ${!older && request() ? `<footer class="decide">${decideButtons()}</footer>` : ''}`
}

// --- Aditi's window -----------------------------------------------------------------------

function talkPanel() {
  const bubble = (each) => {
    if (each.by === 'me') return `<li class="mine"><div><p>${each.text}</p></div></li>`
    if (each.card) return `<li>${face('aditi', 36)}<div class="wide"><p>I understood this. Is it right?</p>${understoodCard()}</div></li>`
    const answer = each.answer
    return `<li>${face('aditi', 36)}<div><p>${answer.says.join('<br>')}</p><small class="looked">Looked at: ${answer.sources.map((source) => `<button class="link" data-page="${source === 'Stock' || source === 'Sales' ? 'stock' : 'money'}">${source}</button>`).join(', ')}</small>
      ${answer.offers.length ? `<div class="offers">${answer.offers.map(([what, name, cost]) => `<button data-do="${what}">${name}<small>${cost} credits</small></button>`).join('')}</div>` : ''}</div></li>`
  }
  return `<header class="who">${face('aditi', 52)}<div><h2>Aditi</h2><p>CEO <i>AI employee</i></p></div>${shut()}</header>
    <ol class="talk" id="talk" data-scrolls><li>${face('aditi', 36)}<div><p>Ask me about your company, or write down what happened. I can look at everything, but I change nothing without you.</p></div></li>
      ${state.talk.map(bubble).join('')}${state.looking ? `<li class="typing">${face('aditi', 36)}<div><p>${signOfState('working')} ${state.looking}</p></div></li>` : ''}</ol>
    <div class="ready">${READY.map((each) => `<button data-ask="${each.key}">${each.ask}</button>`).join('')}<button data-write>${SENTENCE}</button></div>
    ${box('talk')}`
}

function understoodCard() {
  const u = UNDERSTOOD
  const shown = state.card
  if (shown === 'saved') {
    return `<div class="understood saved"><p>${icon('check')}<b>Saved.</b> 5 kg soy wax for ₹900. <button class="link" data-do="undo">Undo</button></p></div>`
  }
  if (shown === 'undone') return '<div class="understood"><p><s>5 kg soy wax for ₹900</s> Undone. The trace stays.</p></div>'
  return `<div class="understood"><h3>${u.title}</h3><dl>${u.rows.map(([name, text]) => `<div><dt>${name}</dt><dd>${text}</dd></div>`).join('')}
    <div class="question"><dt>${u.question}</dt><dd>${u.answers.map((each, i) => `<button data-seller="${i}" aria-pressed="${state.seller === i}">${each}</button>`).join('')}</dd></div></dl>
    <ul class="effects">${u.effects.map(([name, was, is]) => `<li>${name}<span>${was}</span><b>${is}</b></li>`).join('')}</ul>
    <div class="buttons"><button class="main" data-do="save" ${state.seller === undefined ? 'disabled' : ''}>Save</button><button data-do="soon">Correct it</button></div></div>`
}

async function ask(key) {
  const found = READY.find((each) => each.key === key)
  openTalk()
  state.talk.push({ by: 'me', text: found.ask })
  for (const look of found.looks) {
    state.looking = look
    drawTalk()
    await sleep(calm.matches ? 100 : 850)
  }
  state.looking = null
  state.talk.push({ by: 'aditi', answer: found })
  drawTalk()
}
async function write(text) {
  openTalk()
  state.talk = state.talk.filter((each) => !each.card)
  state.talk.push({ by: 'me', text })
  state.looking = 'Reads what you wrote'
  state.card = 'asking'
  state.seller = undefined
  drawTalk()
  await sleep(calm.matches ? 100 : 700)
  state.looking = null
  state.talk.push({ by: 'aditi', card: true })
  drawTalk()
}
function sayIt(text) {
  const clean = text.trim()
  if (!clean) return
  const found = READY.find((each) => each.ask.toLowerCase().replace('?', '') === clean.toLowerCase().replace('?', ''))
  if (found) return ask(found.key)
  if (/^(bought|paid|sold|made|used)\b/i.test(clean)) return write(SENTENCE)
  openTalk()
  state.talk.push({ by: 'me', text: clean.replace(/[<>&]/g, '') })
  state.talk.push({ by: 'aditi', answer: { says: ['This is only a draft. I can answer the questions below, and one sentence to write down.'], sources: [], offers: [] } })
  drawTalk()
}
function openTalk() {
  if (state.side?.kind === 'talk') return
  closeCard()
  state.side = { kind: 'talk' }
  drawSide()
  drawFrame()
}
function drawTalk() {
  if (state.side?.kind !== 'talk') return
  sideBox.innerHTML = talkPanel()
  const list = $('#talk')
  list.scrollTop = list.scrollHeight
}

// --- The right side -----------------------------------------------------------------------

function drawSide() {
  const side = state.side
  app.classList.toggle('has-side', Boolean(side))
  if (!side) {
    sideBox.innerHTML = ''
    return
  }
  if (side.kind === 'talk') return drawTalk()
  const list = $('.talk, .body', sideBox)
  const scroll = list?.scrollTop ?? 0
  const atEnd = !list || list.scrollHeight - list.clientHeight - scroll < 40
  sideBox.innerHTML = side.kind === 'member' ? memberPanel(side.id) : conversationPanel(side.id)
  const fresh = $('.talk, .body', sideBox)
  if (fresh) fresh.scrollTop = side.kind === 'conversation' && atEnd ? fresh.scrollHeight : scroll
}

// --- The other pages ----------------------------------------------------------------------

const samePage = (name, what) => `<div class="plain-page"><h1>${name}</h1><section class="stays"><h2>This page stays as it is today</h2><p>${what}</p><p>Only the frame around it changes.</p></section></div>`

function controlPage() {
  const tabs = [['decisions', 'Decisions'], ['rules', 'Rules'], ['company', 'This company']]
  const row = (name, text, value) => `<li><span><b>${name}</b><small>${text}</small></span>${value}</li>`
  const bodies = {
    decisions: `<ul class="rows">${row('Order gift boxes and labels for ₹8,162', '1 December, asked by Aditi', '<em class="ok">You said yes</em>')}${row('Order glass jars for ₹14,900', '24 November, asked by Aditi', '<em>You asked for a change</em>')}${row('Write 2 reminders', 'Thursday, by Rohan', '<em class="ok">Your rule allowed it</em>')}</ul>`,
    rules: `<ul class="rows">${row('Orders up to ₹2,000', 'Neha may do it alone and tell you', '<em class="ok">Allowed</em>')}${row('Orders above ₹2,000', 'You are always asked', '<em>Asks you</em>')}${row('Letters to customers', 'Nobody sends anything. You send it yourself', '<em>Never</em>')}</ul>`,
    company: `<ul class="rows">${row('Always keep in hand', 'Nobody may order below this without asking you', '<strong>₹30,000</strong>')}${row('Remind a late customer after', 'You can change it at any time', '<strong>7 days</strong>')}${row('Keep stock for', 'Neha plans with this number', '<strong>30 days</strong>')}${row('The AI may read along', 'Claude reads what is needed for the work, names are hidden', '<em class="ok">You agreed</em>')}</ul>`,
  }
  return `<div class="plain-page"><h1>Control</h1><div class="tabs" role="tablist">${tabs.map(([key, name]) => `<button role="tab" aria-selected="${state.control === key}" data-control="${key}">${name}</button>`).join('')}</div>${bodies[state.control]}</div>`
}

function walletPage() {
  return `<div class="plain-page"><h1>Credits</h1><section class="balance"><p><b>82</b> credits left</p><div class="left"><i style="width:82%"></i></div><button class="main" data-do="soon">Ask for credits</button></section>
    <ul class="rows">${WALLET.map(([when, what, who, credits]) => `<li><span><b>${what}</b><small>${when}${who ? `, ${who}` : ''}</small></span><strong class="${credits > 0 ? 'plus' : ''}">${credits > 0 ? '+' : '−'}${Math.abs(credits)}</strong></li>`).join('')}</ul>
    <p class="hint">Looking, approving and writing down cost nothing. If you say no to a proposal, its credits come back.</p></div>`
}

const menuPage = () => `<div class="plain-page"><h1>Menu</h1><div class="stack menu">
  <button data-page="stock">${icon('stock')}Stock</button><button data-page="control">${icon('control')}Control</button><button data-page="wallet">${icon('coin')}Credits<small>82 left</small></button></div>
  <h2>Companies</h2><div class="stack menu"><button data-do="soon">${COMPANY}<small>You look at it now</small></button><button data-do="soon">Add a company</button><button data-do="soon">Log out</button></div></div>`

function accountMenu() {
  const open = $('#account')
  if (open) return open.remove()
  const menu = document.createElement('div')
  menu.id = 'account'
  menu.innerHTML = `<h2>Companies</h2><button data-do="soon">${COMPANY}<small>You look at it now</small></button><button data-do="soon">Banyan Design Studio<small>Sample company</small></button><button data-do="soon">Add a company</button><hr><button data-do="soon">Log out</button>`
  app.append(menu)
}

let toast = 0
function soon(text = 'In this draft this button does nothing yet.') {
  clearTimeout(toast)
  $('#toast').textContent = text
  $('#toast').hidden = false
  toast = setTimeout(() => ($('#toast').hidden = true), 2600)
}

// --- Clicks and keys ----------------------------------------------------------------------

const DO = {
  account: accountMenu,
  talk: () => (state.side?.kind === 'talk' ? DO['close-side']() : openTalk()),
  'close-side'() {
    if (state.side?.kind === 'member') state.panelShut = true
    state.side = null
    drawSide()
    drawFrame()
  },
  'close-card'() {
    const id = closeCard()
    if (id) office?.focusTag(id)
  },
  more() {
    const id = state.member ?? state.side?.id
    state.panelShut = false
    state.side = { kind: 'member', id }
    if (isPhone()) closeCard()
    drawSide()
  },
  conversation(button) {
    state.side = { kind: 'conversation', id: button.dataset.id }
    closeCard()
    drawSide()
    drawFrame()
  },
  restock: startRestock,
  play,
  pause() {
    state.playing = false
    clearTimeout(timer)
    token += 1
    drawStrip()
  },
  'step-back'() {
    state.playing = false
    goStep(state.step - 1, { fly: false })
  },
  'step-on'() {
    state.playing = false
    goStep(state.step + 1)
  },
  save() {
    state.card = 'saved'
    drawTalk()
  },
  undo() {
    state.card = 'undone'
    drawTalk()
  },
  soon: () => soon(),
}

document.addEventListener('click', (event) => {
  const button = event.target.closest('button, [data-do]')
  if (!event.target.closest('#account') && !button?.matches('[data-do=account]')) $('#account')?.remove()
  if (!button) return
  const data = button.dataset
  if (data.draft) return setDraft(data.draft)
  if (data.device) return setDevice(data.device)
  if (data.page) return openPage(data.page)
  if (data.view) {
    state.view = data.view
    closeCard()
    return void drawPage()
  }
  if (data.zoom) return data.zoom === 'all' ? office?.showAll() : office?.zoomBy(data.zoom === 'in' ? 1.5 : 1 / 1.5)
  if (data.decide) return decide(data.decide)
  if (data.tab) {
    state.tab = data.tab
    return drawSide()
  }
  if (data.control) {
    state.control = data.control
    return void (pageBox.innerHTML = controlPage())
  }
  if (data.ask) return void ask(data.ask)
  if ('write' in data) return void write(SENTENCE)
  if (data.seller) {
    state.seller = Number(data.seller)
    return drawTalk()
  }
  if (data.member && !button.classList.contains('tag')) return choose(data.member)
  if (data.do) DO[data.do]?.(button)
})

document.addEventListener('submit', (event) => {
  event.preventDefault()
  const field = $('input', event.target)
  const text = field.value
  field.value = ''
  sayIt(text)
})

document.addEventListener('keydown', (event) => {
  if (event.key !== 'Escape') return
  if (state.member) DO['close-card']()
  else if (state.side) DO['close-side']()
})

// --- Which draft, which size --------------------------------------------------------------

function setDraft(draft) {
  state.draft = draft
  for (const button of document.querySelectorAll('[data-draft]')) button.setAttribute('aria-pressed', button.dataset.draft === draft)
  if (state.page === 'office') {
    closeCard()
    if (!roomsShown()) state.view = 'rooms'
    return drawPage()
  }
  state.view = 'rooms'
  openPage('office')
}
function setDevice(device) {
  state.device = device
  document.body.dataset.device = device
  for (const button of document.querySelectorAll('[data-device]')) button.setAttribute?.('aria-pressed', button.dataset.device === device)
}

new ResizeObserver(([entry]) => {
  const width = entry.contentRect.width
  const size = width < 768 ? 'phone' : width < 1180 ? 'laptop' : 'wide'
  if (size === state.size && pageBox.innerHTML) return
  const changed = (size === 'phone') !== (state.size === 'phone') || !pageBox.innerHTML
  state.size = size
  app.dataset.size = size
  if (changed) {
    closeCard()
    state.side = null
    drawPage()
  }
  drawFrame()
  drawSide()
}).observe(app)

prepareLooks()
window.draft = {
  state, setDraft, openPage, goStep, startRestock,
  /** For measure.mjs */
  async crowd(count) {
    makeCrowd(count)
    prepareLooks()
    clearTimeout(timer)
    token += 1
    state.playing = false
    state.page = 'office'
    state.view = 'rooms'
    await drawPage()
  },
}
setDraft('a')
setDevice('laptop')
if (state.playing) timer = setTimeout(() => state.step === 0 && state.playing && goStep(1), 2200)
