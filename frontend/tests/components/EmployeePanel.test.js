import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ApiError } from '@/api/client.js'
import { getOrgGraph } from '@/api/companies.js'
import { getProfile, takeStep } from '@/api/members.js'
import { askForWork, listTasks } from '@/api/tasks.js'
import EmployeePanel from '@/components/office/EmployeePanel.vue'
import { useOrgStore } from '@/stores/org.js'
import { useSessionStore } from '@/stores/session.js'

import { makeTask, ME, ORG_GRAPH } from '../helpers.js'

vi.mock('@/api/companies.js', () => ({ getOrgGraph: vi.fn() }))
vi.mock('@/api/members.js', () => ({ getProfile: vi.fn(), takeStep: vi.fn() }))
vi.mock('@/api/tasks.js', () => ({ askForWork: vi.fn(), listTasks: vi.fn() }))

const JOB = {
  member_id: 'isha',
  can_work: true,
  mission: 'Never run out of stock.',
  responsibilities: ['Check the stock.'],
  out_of_scope: ['Placing orders.'],
  may_use: ['See the stock of every item'],
  work: [{ key: 'inv.stock_report', title: 'Stock report' }],
  contact_id: 'ceo',
  requests: [],
  works_when: [
    { label: 'Every Monday at 8:00', next_run_at: '2031-01-06T02:30:00Z' },
    { label: 'When stock is low', next_run_at: null },
  ],
}
/** The CEO's own work, and Isha's that the CEO passes on. */
const CEO_JOB = {
  ...JOB,
  member_id: 'ceo',
  mission: 'Bring the work together.',
  work: [{ key: 'inv.restock', title: 'Restock' }],
  requests: [
    { key: 'inv.restock', button: 'Prepare a restock', done_by_id: 'ceo' },
    { key: 'inv.stock_report', button: 'Check stock now', done_by_id: 'isha' },
  ],
}
const NO_JOB = {
  ...JOB,
  can_work: false,
  mission: null,
  responsibilities: [],
  out_of_scope: [],
  may_use: [],
  work: [],
  works_when: [],
}

let wrapper
let router

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = ME.user
  session.memberships = ME.memberships
  getOrgGraph.mockResolvedValue(ORG_GRAPH)
  getProfile.mockImplementation(async (_, memberId) => ({
    ...({ isha: JOB, ceo: CEO_JOB }[memberId] ?? NO_JOB),
    member_id: memberId,
  }))
  listTasks.mockResolvedValue({ items: [], nextCursor: null })
})

afterEach(() => {
  wrapper?.unmount()
  vi.useRealTimers()
})

async function open(memberId = 'isha') {
  await useOrgStore().load('c-sample')
  router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/', name: 'home', component: { template: '<p />' } }],
  })
  await router.push(`/?member=${memberId}`)
  wrapper = mount(EmployeePanel, {
    props: { memberId },
    attachTo: document.body,
    global: { plugins: [PrimeVue, router] },
  })
  await flushPromises()
}

const text = () => document.querySelector('.profile').textContent.replace(/\s+/g, ' ')
const button = (label) =>
  [...document.querySelectorAll('.profile button')].find((b) => b.textContent.trim() === label)

describe('the link to the desk', () => {
  it('is there for a desk that opens', async () => {
    await open()

    expect(text()).toContain('Open the desk')
  })

  it('is left out where a staff login may not open the desk (S29-07)', async () => {
    getOrgGraph.mockResolvedValue({
      ...ORG_GRAPH,
      members: ORG_GRAPH.members.map((m) => ({ ...m, may_open_desk: false })),
    })
    await open()

    expect(text()).not.toContain('Open the desk')
  })
})

describe('an employee with a job', () => {
  it('says what they do, may use and when they work', async () => {
    await open()

    expect(getProfile).toHaveBeenCalledWith('c-sample', 'isha')
    for (const part of [
      'Inventory Manager',
      'Never run out of stock.',
      'Check the stock.',
      'See the stock of every item',
      'Placing orders.',
      'Every Monday at 8:00 (next: on 6 Jan',
      'When stock is low',
      'Nothing yet.',
    ]) {
      expect(text()).toContain(part)
    }
  })

  it('cannot be asked; the owner is sent to the CEO', async () => {
    await open()

    expect(text()).toContain('Isha gets work from Aditi.')
    expect(button('Check stock now')).toBeUndefined()
    button('Ask Aditi').click()
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ member: 'ceo' })
  })

  it('makes room for the task that is opened', async () => {
    listTasks.mockResolvedValue({ items: [makeTask()], nextCursor: null })
    await open()

    button('Stock report').click()
    await flushPromises()

    expect(router.currentRoute.value.query).toEqual({ task: 't1' })
  })

})

describe('the CEO, whom the owner talks to', () => {
  const restock = (changes) =>
    makeTask({ type: 'inv.restock', title: 'Restock', member_id: 'ceo', ...changes })

  it('starts a restock once, shows it, and offers the next one when it is done', async () => {
    vi.useFakeTimers()
    askForWork.mockResolvedValue(restock({ status: 'ready' }))
    await open('ceo')
    listTasks.mockResolvedValue({
      items: [restock({ status: 'running', headline: null })],
      nextCursor: null,
    })

    button('Prepare a restock').click()
    await flushPromises()

    expect(askForWork).toHaveBeenCalledWith('c-sample', { memberId: 'ceo', type: 'inv.restock' })
    expect(button('Prepare a restock')).toBeUndefined()
    expect(button('Working on it').disabled).toBe(true)
    button('Working on it').click()
    await flushPromises()
    expect(askForWork).toHaveBeenCalledTimes(1)
    expect(text()).toContain('Aditi is working on it now.')
    // The owner has to find the way to the answer
    expect(text()).toContain('on Home')
    expect(document.querySelector('.profile .p-message a').getAttribute('href')).toBe('/')

    listTasks.mockResolvedValue({
      items: [restock({ headline: 'Nothing to order.' })],
      nextCursor: null,
    })
    await vi.advanceTimersByTimeAsync(3000)
    await flushPromises()
    expect(text()).toContain('Nothing to order.')
    expect(button('Prepare a restock').disabled).toBe(false)
  })

  it('passes a stock check on, and the owner sees that task', async () => {
    askForWork.mockResolvedValue(makeTask({ id: 't9', status: 'ready' }))
    await open('ceo')

    button('Check stock now').click()
    await flushPromises()

    expect(askForWork).toHaveBeenCalledWith('c-sample', {
      memberId: 'ceo',
      type: 'inv.stock_report',
    })
    expect(router.currentRoute.value.query).toEqual({ task: 't9' })
  })

  it('is busy from the first click, before the server has answered', async () => {
    askForWork.mockReturnValue(new Promise(() => {}))
    await open('ceo')

    button('Check stock now').click()
    await flushPromises()

    expect(button('Working on it').disabled).toBe(true)
  })

  it('explains why work could not start', async () => {
    askForWork.mockRejectedValue(new ApiError(409, 'cannot_run', 'Nobody can do this yet.'))
    await open('ceo')

    button('Check stock now').click()
    await flushPromises()

    expect(text()).toContain('Nobody can do this yet.')
    expect(button('Check stock now').disabled).toBe(false)
  })

  it('offers staff no button', async () => {
    const [owner] = ME.memberships
    useSessionStore().memberships = [{ ...owner, role: 'staff' }]
    await open('ceo')

    expect(text()).toContain('Bring the work together.')
    expect(button('Prepare a restock')).toBeUndefined()
  })
})

describe('someone without a job in the app', () => {
  it('says that an AI employee cannot work yet', async () => {
    getProfile.mockResolvedValue({ ...NO_JOB, member_id: 'isha' })
    await open('isha')

    expect(text()).toContain('Isha cannot work yet.')
    expect(button('Check stock now')).toBeUndefined()
  })

  it('says that a person does their own work', async () => {
    await open('ravi')

    expect(text()).toContain('Ravi is a person')
  })
})

describe('probation, pause and letting go', () => {
  const NOTHING = {
    done: 0,
    approved: 0,
    changed: 0,
    rejected: 0,
    waiting: 0,
    corrected: 0,
    marked_right: 0,
    marked_wrong: 0,
  }
  function employee(status, steps, evidence = {}, dates = {}) {
    return {
      ...JOB,
      status,
      supervision: {
        evidence: { ...NOTHING, ...evidence },
        steps,
        started_on: '2026-12-13',
        ended_on: null,
        ...dates,
      },
    }
  }
  const trial = (evidence) => employee('probation', ['end_probation', 'pause', 'let_go'], evidence)

  it('shows what the records say about the work', async () => {
    getProfile.mockResolvedValue(
      trial({
        done: 6,
        approved: 3,
        changed: 1,
        waiting: 1,
        corrected: 1,
        marked_right: 4,
        marked_wrong: 1,
      }),
    )
    await open()

    for (const part of [
      'On probation since 13 Dec 2026: Isha asks you before every change.',
      '6 tasks finished.',
      'Requests to you: 3 approved, 1 changed, 1 waiting for you.',
      'In 1 task the app found a mistake before you saw it',
      'You marked 4 as right and 1 as wrong.',
    ]) {
      expect(text()).toContain(part)
    }
  })

  it('ends the probation and shows the new state', async () => {
    getProfile.mockResolvedValue(trial())
    await open()
    expect(text()).toContain('0 tasks finished.')
    expect(text()).toContain('You have not marked any work yet.')
    const over = employee('active', ['pause', 'let_go'], {}, { ended_on: '2026-12-20' })
    takeStep.mockResolvedValue(over)
    getProfile.mockResolvedValue(over)

    button('End probation').click()
    button('End probation').click()
    await flushPromises()

    expect(takeStep).toHaveBeenCalledTimes(1)
    expect(takeStep).toHaveBeenCalledWith('c-sample', 'isha', 'end_probation')
    expect(text()).toContain('You ended the probation on 20 Dec 2026.')
    expect(button('End probation')).toBeUndefined()
  })

  it('pauses and goes on', async () => {
    getProfile.mockResolvedValue(employee('paused', ['go_on', 'let_go']))
    await open()

    expect(text()).toContain('Isha is paused and does no work until you say so.')
    button('Go on working').click()
    await flushPromises()
    expect(takeStep).toHaveBeenCalledWith('c-sample', 'isha', 'go_on')
  })

  it('asks once more before letting somebody go, then closes the profile', async () => {
    getProfile.mockResolvedValue(trial())
    await open()

    button('Let go').click()
    await flushPromises()
    expect(takeStep).not.toHaveBeenCalled()
    expect(text()).toContain('You cannot take this back')
    button('Back').click()
    await flushPromises()
    button('Let go').click()
    await flushPromises()
    getOrgGraph.mockResolvedValue({
      ...ORG_GRAPH,
      members: ORG_GRAPH.members.filter(({ id }) => id !== 'isha'),
      former: [{ id: 'isha', display_name: 'Isha', title: 'Inventory Manager' }],
    })
    button('Yes, let Isha go').click()
    await flushPromises()

    expect(takeStep).toHaveBeenCalledWith('c-sample', 'isha', 'let_go')
    expect(wrapper.emitted('close')).toBeTruthy()
    expect(useOrgStore().nameOf('isha')).toBe('Isha')
  })

  it('explains why a step is not possible', async () => {
    getProfile.mockResolvedValue(trial())
    takeStep.mockRejectedValue(new ApiError(409, 'not_possible', 'Isha is not on probation.'))
    await open()

    button('End probation').click()
    await flushPromises()

    expect(text()).toContain('Isha is not on probation.')
  })

  it('shows staff none of this', async () => {
    getProfile.mockResolvedValue({ ...trial(), supervision: null })
    await open()

    expect(text()).not.toContain('How Isha is doing')
    expect(button('Pause')).toBeUndefined()
  })
})
