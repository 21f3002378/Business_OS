import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { fillWithMadeUpRecords, getMadeUpRecords } from '@/api/builder.js'
import { ApiError } from '@/api/client.js'
import { getOrgGraph } from '@/api/companies.js'
import { getConversation, listConversations } from '@/api/conversations.js'
import { askToHire, getHiring } from '@/api/hiring.js'
import { getLive } from '@/api/live.js'
import { listInternalOrders } from '@/api/clientWork.js'
import { getProfile } from '@/api/members.js'
import { listPosts } from '@/api/posts.js'
import { listTeams, teamCard } from '@/api/teams.js'
import { getTask, listTasks } from '@/api/tasks.js'
import { DRAG_TYPE } from '@/lib/catalogPick.js'
import { useStreamStore } from '@/stores/live.js'
import { useSessionStore } from '@/stores/session.js'
import OfficeView from '@/views/OfficeView.vue'

import { makeTask, ME, ORG_GRAPH } from '../helpers.js'

vi.mock('@/api/builder.js', () => ({ getMadeUpRecords: vi.fn(), fillWithMadeUpRecords: vi.fn() }))
vi.mock('@/api/companies.js', () => ({ getOrgGraph: vi.fn(), archiveCompany: vi.fn() }))
vi.mock('@/api/tasks.js', () => ({ getTask: vi.fn(), listTasks: vi.fn() }))
vi.mock('@/api/live.js', () => ({ getLive: vi.fn(), openStream: vi.fn() }))
vi.mock('@/api/conversations.js', () => ({ getConversation: vi.fn(), listConversations: vi.fn() }))
vi.mock('@/api/hiring.js', () => ({ askToHire: vi.fn(), getHiring: vi.fn() }))
vi.mock('@/api/members.js', () => ({ getProfile: vi.fn(), takeStep: vi.fn() }))
vi.mock('@/api/clientWork.js', () => ({ listInternalOrders: vi.fn() }))
vi.mock('@/api/teams.js', () => ({
  listTeams: vi.fn(),
  teamCard: vi.fn(),
  setUpTeam: vi.fn(),
  firstWeekOf: vi.fn(),
}))
vi.mock('@/api/posts.js', () => ({ listPosts: vi.fn(), addAiPost: vi.fn(), markPerson: vi.fn() }))
vi.mock('@/api/research.js', () => ({ askVikram: vi.fn(), answerOfTask: vi.fn() }))

const NOTHING = { members: [], handovers: [], processes: [], rooms: [], recent: [] }
const free = (member_id) => ({
  member_id,
  state: 'free',
  task_id: null,
  title: null,
  given_by_id: null,
  waits_for_ids: [],
  more: 0,
  last: null,
  next: null,
})

const HIRING = { can_hire: true, member_id: 'ceo', offers: ['Check the stock', 'Remind customers'] }
const TALK = {
  task_id: 't-top',
  title: 'Restock',
  status: 'waiting_approval',
  started_at: '2026-12-13T04:00:00Z',
  member_ids: ['ceo', 'isha'],
  lines: [
    line('started', null, 'ceo', 'soy wax runs low'),
    line('asked', 'ceo', 'isha', 'Please look at the stock.'),
    line('answered', 'isha', 'ceo', 'Soy wax lasts 6 days.'),
    { ...line('asked_owner', 'ceo', null, null), hidden: true },
  ],
}

function line(kind, from, to, text) {
  return {
    key: `${kind}:1`,
    kind,
    at: '2026-12-13T04:00:00Z',
    from_id: from,
    to_id: to,
    text,
    hidden: false,
    task_id: 't-top',
  }
}

/** A restock: Aditi asked Isha, or Aditi waits for the owner. */
function restock(status) {
  const waiting = status === 'waiting_children'
  return {
    members: [
      {
        ...free('ceo'),
        state: waiting ? 'with_colleagues' : 'waits_for_you',
        title: 'Restock',
        task_id: 't-top',
        waits_for_ids: waiting ? ['isha'] : [],
      },
      waiting
        ? {
            ...free('isha'),
            state: 'working',
            title: 'Stock report',
            task_id: 't-stock',
            given_by_id: 'ceo',
          }
        : free('isha'),
    ],
    handovers: waiting
      ? [
          {
            task_id: 't-stock',
            title: 'Stock report',
            from_id: 'ceo',
            to_id: 'isha',
            status: 'running',
          },
        ]
      : [],
    processes: [
      {
        task_id: 't-top',
        name: 'Restock',
        because: 'soy wax runs low',
        leader_id: 'ceo',
        status,
        started_at: '2026-12-13T04:00:00Z',
        steps: [
          {
            task_id: 't-stock',
            title: 'Stock report',
            member_id: 'isha',
            status: waiting ? 'running' : 'done',
          },
        ],
      },
    ],
  }
}

let wrapper
let router

beforeEach(() => {
  vi.resetAllMocks()
  vi.useFakeTimers()
  localStorage.clear()
  sessionStorage.clear()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = ME.user
  session.memberships = ME.memberships
  getOrgGraph.mockResolvedValue(ORG_GRAPH)
  getLive.mockResolvedValue(NOTHING)
  getMadeUpRecords.mockResolvedValue({ possible: false })
  getHiring.mockResolvedValue(HIRING)
  getConversation.mockResolvedValue(TALK)
  listConversations.mockResolvedValue({ items: [], nextCursor: null })
  getProfile.mockResolvedValue({ member_id: 'isha', can_work: false, requests: [] })
  listTasks.mockResolvedValue({ items: [], nextCursor: null })
})

afterEach(() => {
  wrapper?.unmount()
  vi.useRealTimers()
})

async function open(path = '/office') {
  router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/office', name: 'office', component: OfficeView },
      { path: '/', name: 'home', component: { template: '<p />' } },
      { path: '/clients', name: 'clients', component: { template: '<p />' } },
    ],
  })
  await router.push(path)
  wrapper = mount(OfficeView, { attachTo: document.body, global: { plugins: [PrimeVue, router] } })
  await flushPromises()
}

const desk = (id) => wrapper.get(`[data-member-id="${id}"]`)

async function changed(live) {
  getLive.mockResolvedValue(live)
  useStreamStore().change = { what: ['task'] }
  await flushPromises()
}

describe('the office as rooms', () => {
  it('has a room for every department and a desk for everybody', async () => {
    await open()

    const rooms = wrapper.findAll('.room-sign').map((each) => each.text())
    expect(rooms).toEqual(['Leadership', 'Inventory', 'Production'])
    expect(desk('ceo').text()).toContain('Aditi')
    expect(desk('ceo').text()).toContain('AI')
    expect(desk('ravi').text()).toContain('Person')
    expect(desk('ravi').attributes('aria-label')).toBe('Ravi, Production Lead, person.')
    expect(wrapper.text()).toContain('It is quiet. Nothing is planned.')
  })

  it('follows a restock until it waits for the owner, without a reload', async () => {
    await open()

    await changed(restock('waiting_children'))
    expect(desk('ceo').attributes('aria-label')).toContain('Waits for Isha: Restock')
    expect(desk('isha').text()).toContain('Stock report')
    expect(wrapper.findAll('path.pair')).toHaveLength(1)

    await changed(restock('waiting_approval'))
    expect(desk('ceo').text()).toContain('Needs you')
    expect(wrapper.findAll('path.pair')).toHaveLength(0)
    expect(wrapper.get('.strip').text()).toContain('Aditi needs your answer: Restock')
    await wrapper.get('.strip button').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query.task).toBe('t-top')
  })

  it('says for a quiet office what comes next, and shows the number of a room', async () => {
    getLive.mockResolvedValue({
      ...NOTHING,
      members: [
        free('ceo'),
        { ...free('isha'), next: { label: 'Stock report', starts_at: '2031-01-06T02:30:00Z' } },
      ],
      rooms: [
        { department_id: 'd-inv', label: 'Days of stock left', unit: 'days', value: 6, note: null },
      ],
    })
    await open()

    expect(wrapper.get('.strip').text()).toContain('It is quiet. Next: Isha on 6 Jan')
    expect(desk('isha').text()).toContain('Next on 6 Jan')
    expect(wrapper.findAll('.room-sign')[1].text()).toContain('6 days of stock left')
  })

  it('opens the small card and the panel for an employee, and closes them', async () => {
    getLive.mockResolvedValue(restock('waiting_children'))
    await open()

    await desk('isha').trigger('click')
    await flushPromises()

    expect(router.currentRoute.value.query.member).toBe('isha')
    const card = wrapper.get('.desk-card')
    expect(card.text()).toContain('Working: Stock report')
    expect(card.text()).toContain('Asked by')
    expect(wrapper.get('.side-panel').attributes('aria-label')).toBe('Isha')

    // The next employee can be clicked while the panel is open
    await desk('ceo').trigger('click')
    await flushPromises()
    expect(wrapper.get('.side-panel').attributes('aria-label')).toBe('Aditi')

    await wrapper.get('.desk-card').trigger('keydown', { key: 'Escape' })
    await flushPromises()
    expect(wrapper.find('.desk-card').exists()).toBe(false)
    expect(router.currentRoute.value.query.member).toBeUndefined()
  })

  it('remembers that the owner closed the panel', async () => {
    await open()
    await desk('isha').trigger('click')
    await flushPromises()

    await wrapper.get('.side-panel .close').trigger('click')
    await flushPromises()
    await desk('ceo').trigger('click')
    await flushPromises()

    expect(wrapper.find('.desk-card').exists()).toBe(true)
    expect(wrapper.find('.side-panel').exists()).toBe(false)
    const more = wrapper.findAll('.desk-card button').find((each) => each.text() === 'More')
    await more.trigger('click')
    expect(wrapper.find('.side-panel').exists()).toBe(true)
  })

  it('offers the made-up records to a new sample company, right where its owner lands', async () => {
    getMadeUpRecords.mockResolvedValue({ possible: true })
    await open()

    expect(wrapper.get('.first-box').text()).toContain('Fill it with made-up records')
  })

  it('gives the keyboard back to the desk, where Escape closes the card too', async () => {
    await open()
    await desk('isha').trigger('click')
    await flushPromises()

    await wrapper.get('.side-panel').trigger('keydown', { key: 'Escape' })
    await flushPromises()
    expect(wrapper.find('.side-panel').exists()).toBe(false)
    expect(document.activeElement).toBe(desk('isha').element)
    await desk('isha').trigger('keydown', { key: 'Escape' })
    await flushPromises()

    expect(wrapper.find('.desk-card').exists()).toBe(false)
  })

  it('opens the panel from the list, also when it was closed in the rooms', async () => {
    await open()
    await desk('isha').trigger('click')
    await flushPromises()
    await wrapper.get('.side-panel .close').trigger('click')
    await router.push({ query: { view: 'list' } })
    await flushPromises()

    const row = wrapper.findAll('button').find((each) => each.text().includes('Ravi'))
    await row.trigger('click')
    await flushPromises()

    expect(wrapper.get('.side-panel').attributes('aria-label')).toBe('Ravi')
    await wrapper.get('.side-panel .close').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query.member).toBeUndefined()
  })

  it('shows the conversation of a piece of work, and nothing can be written there', async () => {
    getLive.mockResolvedValue(restock('waiting_children'))
    await open()
    await desk('isha').trigger('click')
    await flushPromises()

    const talk = wrapper
      .findAll('.desk-card button')
      .find((each) => each.text() === 'Show the conversation')
    await talk.trigger('click')
    await flushPromises()

    expect(getConversation).toHaveBeenCalledWith('c-sample', 't-stock')
    const panel = wrapper.get('.side-panel')
    expect(panel.text()).toContain('The answers are word for word.')
    expect(panel.text()).toContain('Aditi to Isha')
    expect(panel.text()).toContain('Soy wax lasts 6 days.')
    expect(panel.text()).toContain('Only the owner sees this.')
    expect(panel.find('textarea, input').exists()).toBe(false)
  })

  it('shows the conversations of a room, and says why there are none', async () => {
    await open()

    await wrapper.findAll('.room-sign')[1].trigger('click')
    await flushPromises()

    expect(listConversations).toHaveBeenCalledWith('c-sample', {
      departmentId: 'd-inv',
      cursor: null,
    })
    const panel = wrapper.get('.side-panel')
    expect(panel.attributes('aria-label')).toBe('Inventory: conversations')
    expect(panel.text()).toContain('Nobody in this room has worked with anybody yet.')
  })
})

describe('work between teams in a room (S45-12)', () => {
  const who = (name, team, teamId) => ({ member_id: name, name, title: null, team_id: teamId, team })
  const ORDER = {
    enquiry_id: 'e1',
    title: 'Labels for the new jars',
    stage: 'job',
    asked_on: '2026-12-22',
    for_team: who('Isha', 'Inventory', 'd-inv'),
    asked_by: who('Aditi', 'Leadership', 'd-lead'),
    by_owner: false,
    known: true,
  }

  it('shows it above the conversations for an owner whose company works for clients', async () => {
    const session = useSessionStore()
    session.memberships = [{ ...ME.memberships[0], packs: ['inventory', 'client_work'] }]
    listInternalOrders.mockResolvedValue({ orders: [ORDER] })
    await open()

    await wrapper.findAll('.room-sign')[1].trigger('click')
    await flushPromises()

    expect(listInternalOrders).toHaveBeenCalledWith('c-sample', 'd-inv')
    const panel = wrapper.get('.side-panel')
    expect(panel.text()).toContain('Between teams')
    expect(panel.text()).toContain('Asked of this team')
    expect(panel.text()).toContain('Asked by Aditi (Leadership) for the Inventory team')
  })

  it('asks for nothing when the company does not work for clients', async () => {
    await open()

    await wrapper.findAll('.room-sign')[1].trigger('click')
    await flushPromises()

    expect(listInternalOrders).not.toHaveBeenCalled()
    expect(wrapper.get('.side-panel').text()).not.toContain('Between teams')
  })
})

describe('the office as a list and as a chart', () => {
  it('lists everybody by room, with the hire box for the owner', async () => {
    await open('/office?view=list')

    expect(wrapper.findAll('.office-list h2').map((each) => each.text())).toEqual([
      'Leadership',
      'Inventory',
      'Production',
    ])
    expect(desk('isha').text()).toContain('Inventory Manager')
    expect(wrapper.text()).toContain('Ask Aditi')

    await desk('isha').trigger('click')
    await flushPromises()
    expect(wrapper.get('.side-panel').attributes('aria-label')).toBe('Isha')
    await wrapper.get('.side-panel .close').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query.member).toBeUndefined()
  })

  it('draws the chart of who reports to whom, and what goes on', async () => {
    getLive.mockResolvedValue(restock('waiting_children'))
    await open('/office?view=chart')

    expect(wrapper.text()).toContain('What is going on')
    expect(desk('ceo').text()).toContain('Waits for Isha: Restock')
    expect(wrapper.get('.ask').text()).toContain('asked for Stock report')
  })

  it('names what always holds, also for staff', async () => {
    getOrgGraph.mockResolvedValue({
      ...ORG_GRAPH,
      limits: [{ title: 'Children', text: 'Only you decide.' }],
    })
    await open('/office?view=list')
    expect(wrapper.text()).toContain('Only you decide.')
  })

  it('still shows the team when nobody knows what they do now', async () => {
    getLive.mockRejectedValue(new Error('down'))
    await open('/office?view=chart')
    expect(desk('isha').text()).toContain('Inventory Manager')
  })

  it('offers made-up records to an empty sample company, once', async () => {
    getMadeUpRecords.mockResolvedValue({ possible: true })
    fillWithMadeUpRecords.mockResolvedValue(makeTask({ status: 'ready' }))
    await open('/office?view=list')
    const fill = wrapper
      .findAll('button')
      .find((each) => each.text() === 'Fill it with made-up records')
    await fill.trigger('click')
    await fill.trigger('click')
    await flushPromises()

    expect(fillWithMadeUpRecords).toHaveBeenCalledTimes(1)
    expect(wrapper.text()).toContain('The made-up records are being written.')

    getTask.mockResolvedValue(makeTask())
    await vi.advanceTimersByTimeAsync(2_000)
    expect(wrapper.text()).not.toContain('made-up records')
  })
})

describe('how a process goes', () => {
  const RESTOCK = {
    key: 'restock',
    name: 'Restock',
    starts_when: ['When a material runs low'],
    steps: [
      { number: 1, member_id: 'isha', title: 'Stock report' },
      { number: 2, member_id: 'ceo', title: 'Restock' },
    ],
  }
  const button = () => wrapper.findAll('button').find((b) => b.text() === 'Restock')

  it('shows who takes part, also when nothing runs, and goes away again', async () => {
    getOrgGraph.mockResolvedValue({ ...ORG_GRAPH, processes: [RESTOCK] })
    await open('/office?view=chart')
    expect(wrapper.text()).not.toContain('Step 1')

    await button().trigger('click')
    expect(button().attributes('aria-pressed')).toBe('true')
    const lens = wrapper.get('.lens').text()
    expect(lens).toContain('1. Isha: Stock report')
    expect(lens).toContain('2. Aditi: Restock')
    expect(lens).toContain('Starts by itself: When a material runs low.')
    expect(wrapper.get('[data-member-id="isha"]').text()).toContain('Step 1')

    await button().trigger('click')
    expect(wrapper.text()).not.toContain('Step 1')
  })

  it('is not there in a company without processes', async () => {
    getOrgGraph.mockResolvedValue({ ...ORG_GRAPH, processes: [] })
    await open('/office?view=chart')

    expect(wrapper.find('.lens').exists()).toBe(false)
  })
})

const text = () => wrapper.text().replace(/\s+/g, ' ')

async function ask(wish) {
  await wrapper.find('textarea').setValue(wish)
  await wrapper.find('form').trigger('submit')
  await flushPromises()
}

describe('hiring with a sentence', () => {
  it('asks the CEO, and opens what the CEO makes of it', async () => {
    askToHire.mockResolvedValue(makeTask({ id: 'h1', type: 'org.hire', status: 'ready' }))
    await open('/office?view=list')
    expect(text()).toContain('Ask Aditi')
    expect(text()).toContain('Remind customers')

    await ask('  someone for reminders ')

    expect(askToHire).toHaveBeenCalledWith('c-sample', 'someone for reminders')
    expect(router.currentRoute.value.query).toEqual({ view: 'list', task: 'h1' })
    expect(wrapper.find('textarea').element.value).toBe('')
  })

  it('sends a double click once', async () => {
    askToHire.mockReturnValue(new Promise(() => {}))
    await open('/office?view=list')
    await wrapper.find('textarea').setValue('someone for reminders')

    wrapper.find('form').trigger('submit')
    wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(askToHire).toHaveBeenCalledTimes(1)
  })

  it('keeps the words when something goes wrong, and needs some', async () => {
    askToHire.mockRejectedValue(new ApiError(0, 'network_error', 'Cannot be reached.'))
    await open('/office?view=list')
    await ask(' ')
    expect(text()).toContain('Write in a few words whom you need.')
    expect(askToHire).not.toHaveBeenCalled()

    await ask('someone for reminders')
    expect(text()).toContain('Cannot be reached.')
    expect(wrapper.find('textarea').element.value).toBe('someone for reminders')
  })

  it('says why an older company cannot hire', async () => {
    getHiring.mockResolvedValue({ can_hire: false, member_id: null, offers: [] })
    await open('/office?view=list')
    expect(text()).toContain('In a new company you can.')
    expect(wrapper.find('textarea').exists()).toBe(false)
  })

  it('is not there for staff', async () => {
    useSessionStore().selectCompany('c-real')
    await open('/office?view=list')
    expect(getHiring).not.toHaveBeenCalled()
    expect(wrapper.find('textarea').exists()).toBe(false)
  })
})

describe('the catalog beside the office (S45-10)', () => {
  const SUPPORT = {
    key: 'support',
    version: 1,
    title: 'Support team',
    about: 'Answers customers.',
    department: 'customer_support',
    department_there: false,
    set_up: false,
    needs_met: true,
    missing_need: null,
    credits_a_month: 120,
    posts: [
      {
        key: 'support_agent',
        title: 'Support agent',
        required: true,
        offered: true,
        held: false,
        holder: null,
        holder_name: null,
        person_only: false,
        offered_as_ai: true,
        tested: [],
        credits_a_month: 120,
      },
    ],
    workflows: [],
    rules: [],
    needs: [],
  }

  const CARD = {
    group_id: 'g1',
    team: {
      key: 'support',
      version: 1,
      title: 'Support team',
      about: 'Answers customers.',
      department: 'customer_support',
      department_there: false,
    },
    set_up: false,
    rows: [],
    held: [],
    workflows: [],
    rules: [],
    needs: [],
    needs_met: true,
    missing_need: null,
    credits_a_month: 120,
    by: null,
  }

  beforeEach(() => {
    listTeams.mockResolvedValue({ teams: [SUPPORT] })
    teamCard.mockResolvedValue(CARD)
    listPosts.mockResolvedValue({ posts: [] })
  })

  const catalogButton = () => wrapper.findAll('button').find((b) => b.text() === 'Open catalog')
  const hint = () => wrapper.get('.pick-hint').element.querySelector('span')?.textContent ?? ''
  const dialogText = () => document.body.querySelector('.p-dialog')?.textContent ?? ''

  async function openCatalog(path) {
    await open(path)
    await catalogButton().trigger('click')
    await flushPromises()
  }

  it('is one button for the owner, and none for staff', async () => {
    await open()
    expect(catalogButton().exists()).toBe(true)
    wrapper.unmount()
    useSessionStore().selectCompany('c-real')
    await open()
    expect(wrapper.findAll('button').some((b) => b.text() === 'Open catalog')).toBe(false)
    expect(wrapper.find('.catalog-drawer').exists()).toBe(false)
    expect(listTeams).not.toHaveBeenCalled()
  })

  it('opens the card of a team pressed and then a room pressed, not the room', async () => {
    await openCatalog()
    expect(wrapper.find('.catalog-drawer').exists()).toBe(true)
    await wrapper.get('[data-item="team:support"]').trigger('click')
    expect(hint()).toBe('Now choose a room for Support team. Press Esc to stop.')
    const sign = wrapper.findAll('.room-sign')[1]
    expect(sign.attributes('aria-label')).toBe('Inventory. Put Support team here.')
    await sign.trigger('click')
    await flushPromises()

    expect(wrapper.find('.side-panel').exists()).toBe(false)
    expect(listConversations).not.toHaveBeenCalled()
    expect(hint()).toBe('')
    expect(teamCard).toHaveBeenCalledWith('c-sample', 'support')
    expect(dialogText()).toContain('Support team')
    expect(dialogText()).toContain('This team gets a room of its own when you add it.')
    // The catalog stays open beside it on a wide screen
    expect(wrapper.find('.catalog-drawer').exists()).toBe(true)
  })

  it('opens the card of a team dropped on a room', async () => {
    await openCatalog()
    const data = { [DRAG_TYPE]: JSON.stringify({ kind: 'team', key: 'support', title: 'Support team' }) }
    const dataTransfer = { types: Object.keys(data), getData: (type) => data[type] ?? '' }
    await wrapper.findAll('.room-sign')[2].trigger('drop', { dataTransfer })
    await flushPromises()
    expect(dialogText()).toContain('Answers customers.')
    expect(wrapper.find('.side-panel').exists()).toBe(false)
  })

  it('ends a pick with Esc, and the keyboard goes back to the item', async () => {
    await openCatalog()
    await wrapper.get('[data-item="team:support"]').trigger('click')
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()
    expect(hint()).toBe('')
    expect(document.activeElement).toBe(wrapper.get('[data-item="team:support"]').element)
    // Nothing picked: a room press shows its conversations again
    await wrapper.findAll('.room-sign')[1].trigger('click')
    await flushPromises()
    expect(wrapper.get('.side-panel').attributes('aria-label')).toBe('Inventory: conversations')
  })

  it('steps aside on a phone after a pick, and comes back with the item at Esc', async () => {
    const wide = window.matchMedia
    window.matchMedia = (query) => ({ ...wide(query), matches: true })
    try {
      await openCatalog()
      expect(router.currentRoute.value.query.view).toBeUndefined()
      expect(wrapper.find('.office-list').exists()).toBe(true)
      await wrapper.get('[data-item="team:support"]').trigger('click')
      await flushPromises()
      expect(wrapper.find('.catalog-drawer').exists()).toBe(false)
      expect(hint()).toContain('Now choose a room for Support team.')

      window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
      await flushPromises()
      expect(wrapper.find('.catalog-drawer').exists()).toBe(true)
      expect(document.activeElement).toBe(wrapper.get('[data-item="team:support"]').element)

      await wrapper.get('[data-item="team:support"]').trigger('click')
      await flushPromises()
      const put = wrapper.findAll('.office-list button').find((b) => b.text() === 'Put it here')
      await put.trigger('click')
      await flushPromises()
      expect(dialogText()).toContain('Support team')
    } finally {
      window.matchMedia = wide
    }
  })

  it('shows the rooms when a pick starts in the chart, and the list puts it on a room too', async () => {
    await openCatalog('/office?view=chart')
    await wrapper.get('[data-item="team:support"]').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query.view).toBe('rooms')

    await router.replace({ query: { view: 'list' } })
    await flushPromises()
    const put = wrapper.findAll('.office-list button').find((b) => b.text() === 'Put it here')
    expect(put.attributes('aria-label')).toBe('Put Support team in Leadership')
    await put.trigger('click')
    await flushPromises()
    expect(dialogText()).toContain('Support team')
  })
})
