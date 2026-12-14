import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { fillWithMadeUpRecords, getMadeUpRecords } from '@/api/builder.js'
import { getOrgGraph } from '@/api/companies.js'
import { getLive } from '@/api/live.js'
import { getTask } from '@/api/tasks.js'
import { useStreamStore } from '@/stores/live.js'
import { useSessionStore } from '@/stores/session.js'
import CompanyView from '@/views/CompanyView.vue'

import { makeTask, ME, ORG_GRAPH } from '../helpers.js'

vi.mock('@/api/builder.js', () => ({ getMadeUpRecords: vi.fn(), fillWithMadeUpRecords: vi.fn() }))
vi.mock('@/api/companies.js', () => ({ getOrgGraph: vi.fn(), archiveCompany: vi.fn() }))
vi.mock('@/api/tasks.js', () => ({ getTask: vi.fn(), listTasks: vi.fn() }))
vi.mock('@/api/live.js', () => ({ getLive: vi.fn(), openStream: vi.fn() }))

const NOTHING = { members: [], handovers: [], processes: [] }
const free = (member_id) => ({
  member_id,
  state: 'free',
  task_id: null,
  title: null,
  given_by_id: null,
  waits_for_ids: [],
  more: 0,
})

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
        ? { ...free('isha'), state: 'working', title: 'Stock report', given_by_id: 'ceo' }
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
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = ME.user
  session.memberships = ME.memberships
  getOrgGraph.mockResolvedValue(ORG_GRAPH)
  getLive.mockResolvedValue(NOTHING)
  getMadeUpRecords.mockResolvedValue({ possible: false })
})

afterEach(() => {
  wrapper?.unmount()
  vi.useRealTimers()
})

async function open() {
  router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/company', name: 'company', component: CompanyView }],
  })
  await router.push('/company')
  wrapper = mount(CompanyView, { global: { plugins: [PrimeVue, router] } })
  await flushPromises()
}

async function changed(live) {
  getLive.mockResolvedValue(live)
  useStreamStore().change = { what: ['task'] }
  await flushPromises()
}

describe('Company', () => {
  it('follows a restock until it waits for the owner, without a reload', async () => {
    await open()
    expect(wrapper.text()).not.toContain('What is going on')

    await changed(restock('waiting_children'))
    expect(wrapper.text()).toContain('What is going on')
    expect(wrapper.text()).toContain('Why: soy wax runs low.')
    expect(wrapper.get('[data-member-id="ceo"]').text()).toContain('Waits for Isha: Restock')
    expect(wrapper.get('[data-member-id="isha"]').text()).toContain('Working: Stock report')
    expect(wrapper.get('.ask').text()).toContain('asked for Stock report')

    await wrapper.get('.ask').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query.task).toBe('t-stock')

    await changed(restock('waiting_approval'))
    expect(wrapper.get('[data-member-id="ceo"]').text()).toContain('Waits for you: Restock')
    expect(wrapper.find('.ask').exists()).toBe(false)
    expect(wrapper.text()).toContain('Your answer')
    expect(wrapper.text()).toContain('Needs your approval')
  })

  it('names what the business does and what always holds', async () => {
    getOrgGraph.mockResolvedValue({
      ...ORG_GRAPH,
      lines: ['Makes and sells: clay pots', 'Teaches: pottery classes'],
      limits: [{ title: 'Children', text: 'Only you decide.' }],
    })
    await open()
    expect(wrapper.text()).toContain('Makes and sells: clay pots · Teaches: pottery classes')
    expect(wrapper.text()).toContain('Only you decide.')
  })

  it('still shows the team when nobody knows what they do now', async () => {
    getLive.mockRejectedValue(new Error('down'))
    await open()
    expect(wrapper.get('[data-member-id="isha"]').text()).toContain('Inventory Manager')
  })

  it('offers made-up records to an empty sample company, once', async () => {
    getMadeUpRecords.mockResolvedValue({ possible: true })
    fillWithMadeUpRecords.mockResolvedValue(makeTask({ status: 'ready' }))
    await open()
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
    await open()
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
    await open()

    expect(wrapper.find('.lens').exists()).toBe(false)
  })
})
