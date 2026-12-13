import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ApiError } from '@/api/client.js'
import { getOrgGraph } from '@/api/companies.js'
import { getProfile } from '@/api/members.js'
import { askForWork, listTasks } from '@/api/tasks.js'
import EmployeeProfileDrawer from '@/components/EmployeeProfileDrawer.vue'
import { useOrgStore } from '@/stores/org.js'
import { useSessionStore } from '@/stores/session.js'

import { makeTask, ME, ORG_GRAPH } from '../helpers.js'

vi.mock('@/api/companies.js', () => ({ getOrgGraph: vi.fn() }))
vi.mock('@/api/members.js', () => ({ getProfile: vi.fn() }))
vi.mock('@/api/tasks.js', () => ({ askForWork: vi.fn(), listTasks: vi.fn() }))

const JOB = {
  member_id: 'isha',
  can_work: true,
  mission: 'Never run out of stock.',
  responsibilities: ['Check the stock.'],
  out_of_scope: ['Placing orders.'],
  may_use: ['See the stock of every item'],
  work: [
    { key: 'inv.stock_report', title: 'Stock report', button: 'Check stock now' },
    { key: 'inv.hidden', title: 'Hidden', button: null },
  ],
  works_when: [
    { label: 'Every Monday at 8:00', next_run_at: '2031-01-06T02:30:00Z' },
    { label: 'When stock is low', next_run_at: null },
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
    ...(memberId === 'isha' ? JOB : NO_JOB),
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
    routes: [{ path: '/', component: { template: '<p />' } }],
  })
  await router.push(`/?member=${memberId}`)
  wrapper = mount(EmployeeProfileDrawer, {
    props: { memberId },
    attachTo: document.body,
    global: { plugins: [PrimeVue, router] },
  })
  await flushPromises()
}

const text = () => document.querySelector('.p-drawer').textContent.replace(/\s+/g, ' ')
const button = (label) =>
  [...document.querySelectorAll('.p-drawer button')].find((b) => b.textContent.trim() === label)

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

  it('starts a check once, shows it, and offers the next one when it is done', async () => {
    vi.useFakeTimers()
    askForWork.mockResolvedValue(makeTask({ status: 'ready' }))
    await open()
    listTasks.mockResolvedValue({
      items: [makeTask({ status: 'running', headline: null })],
      nextCursor: null,
    })

    button('Check stock now').click()
    await flushPromises()

    expect(askForWork).toHaveBeenCalledWith('c-sample', {
      memberId: 'isha',
      type: 'inv.stock_report',
    })
    expect(button('Check stock now')).toBeUndefined()
    expect(button('Working on it').disabled).toBe(true)
    button('Working on it').click()
    await flushPromises()
    expect(askForWork).toHaveBeenCalledTimes(1)
    expect(text()).toContain('Isha is working on it now.')

    listTasks.mockResolvedValue({ items: [makeTask()], nextCursor: null })
    await vi.advanceTimersByTimeAsync(3000)
    await flushPromises()
    expect(text()).toContain('Soy wax lasts 6 days.')
    expect(button('Check stock now').disabled).toBe(false)
  })

  it('is busy from the first click, before the server has answered', async () => {
    askForWork.mockReturnValue(new Promise(() => {}))
    await open()

    button('Check stock now').click()
    await flushPromises()

    expect(button('Working on it').disabled).toBe(true)
  })

  it('explains why a check could not start', async () => {
    askForWork.mockRejectedValue(new ApiError(409, 'cannot_run', 'Isha cannot do this yet.'))
    await open()

    button('Check stock now').click()
    await flushPromises()

    expect(text()).toContain('Isha cannot do this yet.')
    expect(button('Check stock now').disabled).toBe(false)
  })

  it('makes room for the task that is opened', async () => {
    listTasks.mockResolvedValue({ items: [makeTask()], nextCursor: null })
    await open()

    button('Stock report').click()
    await flushPromises()

    expect(router.currentRoute.value.query).toEqual({ task: 't1' })
  })

  it('offers staff no button', async () => {
    const [owner] = ME.memberships
    useSessionStore().memberships = [{ ...owner, role: 'staff' }]
    await open()

    expect(text()).toContain('Never run out of stock.')
    expect(button('Check stock now')).toBeUndefined()
  })
})

describe('someone without a job in the app', () => {
  it('says that an AI employee cannot work yet', async () => {
    await open('ceo')

    expect(text()).toContain('Aditi cannot work yet.')
    expect(button('Check stock now')).toBeUndefined()
  })

  it('says that a person does their own work', async () => {
    await open('ravi')

    expect(text()).toContain('Ravi is a person')
  })
})
