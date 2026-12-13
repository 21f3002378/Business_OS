import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { decide, listWaitingApprovals } from '@/api/approvals.js'
import { ApiError } from '@/api/client.js'
import { getOrgGraph } from '@/api/companies.js'
import { getOverview } from '@/api/overview.js'
import { listTasks } from '@/api/tasks.js'
import { useSessionStore } from '@/stores/session.js'
import OverviewView from '@/views/OverviewView.vue'

import { makeApproval, makeTask, ME, ORG_GRAPH } from '../helpers.js'

vi.mock('@/api/approvals.js', () => ({ decide: vi.fn(), listWaitingApprovals: vi.fn() }))
vi.mock('@/api/companies.js', () => ({ getOrgGraph: vi.fn(), createCompany: vi.fn() }))
vi.mock('@/api/overview.js', () => ({ getOverview: vi.fn() }))
vi.mock('@/api/tasks.js', () => ({ listTasks: vi.fn(), getTask: vi.fn() }))

let wrapper
/** What the server says now, per list. */
let server

beforeEach(() => {
  vi.resetAllMocks()
  vi.useFakeTimers()
  localStorage.clear()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = ME.user
  session.memberships = ME.memberships
  server = { today: [], needs_you: [], approvals: [] }
  listWaitingApprovals.mockImplementation(async () => server.approvals)
  getOrgGraph.mockResolvedValue(ORG_GRAPH)
  getOverview.mockResolvedValue({ currency: 'INR', key_numbers: [] })
  listTasks.mockImplementation(async (_, { view }) => ({ items: server[view], nextCursor: null }))
})

afterEach(() => {
  wrapper?.unmount()
  vi.useRealTimers()
})

async function mountView() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/', component: OverviewView }],
  })
  await router.push('/')
  wrapper = mount(OverviewView, { global: { plugins: [PrimeVue, router] } })
  await flushPromises()
  return router
}

const panel = (title) =>
  wrapper.findAll('.p-card').find((card) => card.find('h2').text() === title)

describe('Overview', () => {
  it('shows what needs the owner and what the team did, in sentences', async () => {
    server.today = [makeTask()]
    server.needs_you = [
      makeTask({ id: 't2', status: 'needs_help', status_reason: 'The AI service is busy.' }),
    ]

    await mountView()

    expect(panel('Team today').text()).toContain('Soy wax lasts 6 days.')
    expect(panel('Team today').text()).toContain('Isha, ')
    expect(panel('Needs you').text()).toContain(
      'Aditi says: Isha could not finish this. The AI service is busy.',
    )
  })

  it('lets the owner answer a request without opening anything', async () => {
    server.needs_you = [makeTask({ id: 'r1', status: 'waiting_approval', member_id: 'ceo' })]
    server.approvals = [makeApproval()]
    await mountView()
    const card = panel('Needs you')
    expect(card.text()).toContain('I recommend ordering wax and jars for ₹404.50.')
    const numbersAsked = getOverview.mock.calls.length

    server.needs_you = []
    server.approvals = []
    server.today = [makeTask({ id: 'r1', headline: 'Ordered 2 items.', member_id: 'ceo' })]
    decide.mockResolvedValue(makeApproval({ status: 'approved' }))
    await card.findAll('button').find((b) => b.text() === 'Approve').trigger('click')
    await flushPromises()

    expect(decide).toHaveBeenCalledWith('c-sample', 'a1', 'approve', undefined)
    expect(panel('Needs you').text()).toContain('Nothing needs you right now.')
    expect(panel('Team today').text()).toContain('Ordered 2 items.')
    expect(getOverview.mock.calls.length).toBeGreaterThan(numbersAsked)
  })

  it('shows a new request by itself when the team has finished', async () => {
    server.today = [makeTask({ id: 'r1', status: 'waiting_children', headline: null })]
    await mountView()

    server.today = [makeTask({ id: 'r1', status: 'waiting_approval', headline: null })]
    server.needs_you = server.today
    server.approvals = [makeApproval()]
    await vi.advanceTimersByTimeAsync(3000)
    await flushPromises()

    expect(panel('Needs you').text()).toContain('I recommend ordering wax and jars')
  })

  it('does not ask for requests that staff may not see', async () => {
    const [owner] = ME.memberships
    useSessionStore().memberships = [{ ...owner, role: 'staff' }]
    server.needs_you = [makeTask({ id: 'r1', status: 'waiting_approval', headline: null })]

    await mountView()

    expect(listWaitingApprovals).not.toHaveBeenCalled()
    expect(panel('Needs you').text()).toContain('Isha is waiting for an answer.')
  })

  it('says so when there is nothing', async () => {
    await mountView()

    expect(panel('Needs you').text()).toContain('Nothing needs you right now.')
    expect(panel('Team today').text()).toContain('Nobody has done anything yet today.')
  })

  it('updates by itself while a task runs, and stops asking afterwards', async () => {
    server.today = [makeTask({ status: 'running', headline: null })]
    await mountView()
    expect(panel('Team today').text()).toContain('Isha is working on it now.')
    const numbersAsked = getOverview.mock.calls.length

    server.today = [makeTask()]
    await vi.advanceTimersByTimeAsync(3000)
    await flushPromises()

    expect(panel('Team today').text()).toContain('Soy wax lasts 6 days.')
    expect(getOverview.mock.calls.length).toBeGreaterThan(numbersAsked)
    const asked = listTasks.mock.calls.length
    await vi.advanceTimersByTimeAsync(60_000)
    expect(listTasks.mock.calls.length).toBe(asked)
  })

  it('does not ask again when the page is left', async () => {
    server.today = [makeTask({ status: 'running' })]
    await mountView()
    const asked = listTasks.mock.calls.length

    wrapper.unmount()
    await vi.advanceTimersByTimeAsync(60_000)

    expect(listTasks.mock.calls.length).toBe(asked)
  })

  it('explains an error in its own panel and tries again', async () => {
    listTasks.mockImplementation(async (_, { view }) => {
      if (view === 'today') throw new ApiError(0, 'network_error', 'Cannot be reached.')
      return { items: [], nextCursor: null }
    })
    await mountView()
    expect(panel('Team today').text()).toContain('Cannot be reached.')
    expect(panel('Needs you').text()).toContain('Nothing needs you right now.')

    listTasks.mockResolvedValue({ items: [makeTask()], nextCursor: null })
    await panel('Team today').find('button').trigger('click')
    await flushPromises()

    expect(panel('Team today').text()).toContain('Soy wax lasts 6 days.')
  })

  it('opens a task and keeps it in the URL', async () => {
    server.today = [makeTask()]
    const router = await mountView()

    await panel('Team today').find('.link-button').trigger('click')
    await flushPromises()

    expect(router.currentRoute.value.query).toEqual({ task: 't1' })
  })
})
