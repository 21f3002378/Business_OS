import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { decide, listTold, listWaitingApprovals, markSeen } from '@/api/approvals.js'
import { ApiError } from '@/api/client.js'
import { getOrgGraph } from '@/api/companies.js'
import { getInsights, getOverview } from '@/api/overview.js'
import { listTasks } from '@/api/tasks.js'
import { useSessionStore } from '@/stores/session.js'
import HomeView from '@/views/HomeView.vue'

import { makeApproval, makeHire, makeTask, ME, ORG_GRAPH } from '../helpers.js'

vi.mock('@/api/approvals.js', () => ({ decide: vi.fn(), listWaitingApprovals: vi.fn(), listTold: vi.fn(), markSeen: vi.fn() }))
vi.mock('@/api/companies.js', () => ({ getOrgGraph: vi.fn(), createCompany: vi.fn() }))
vi.mock('@/api/overview.js', () => ({ getOverview: vi.fn(), getInsights: vi.fn() }))
vi.mock('@/api/tasks.js', () => ({ listTasks: vi.fn(), getTask: vi.fn(), askForWork: vi.fn() }))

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
  server = { today: [], needs_you: [], approvals: [], told: [] }
  listTold.mockImplementation(async () => server.told)
  listWaitingApprovals.mockImplementation(async () => server.approvals)
  getOrgGraph.mockResolvedValue(ORG_GRAPH)
  getOverview.mockResolvedValue({ currency: 'INR', key_numbers: [] })
  getInsights.mockResolvedValue({ currency: 'INR', insights: [] })
  listTasks.mockImplementation(async (_, { view }) => ({ items: server[view], nextCursor: null }))
})

afterEach(() => {
  wrapper?.unmount()
  vi.useRealTimers()
})

async function mountView() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: HomeView },
      { path: '/office', name: 'office', component: { template: '<p>office</p>' } },
    ],
  })
  await router.push('/')
  wrapper = mount(HomeView, { global: { plugins: [PrimeVue, router] } })
  await flushPromises()
  return router
}

const panel = (title) =>
  wrapper.findAll('.p-card').find((card) => card.find('h2').text() === title)
/** With nothing in it, "Needs you" is one line, not a box. */
const calm = () => wrapper.find('.task-calm')

describe('Home', () => {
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

  it('never says that nothing needs the owner while a material is gone today', async () => {
    const { askForWork } = await import('@/api/tasks.js')
    getOverview.mockResolvedValue({
      currency: 'INR',
      key_numbers: [],
      runs_out: { material: 'Glass jars', member_id: 'ceo', type: 'inv.restock' },
    })
    await mountView()

    expect(wrapper.text()).toContain('Glass jars runs out today.')
    expect(wrapper.text()).not.toContain('Nothing needs you right now.')

    getOverview.mockResolvedValue({ currency: 'INR', key_numbers: [] })
    await wrapper
      .findAll('button')
      .find((b) => b.text() === 'Ask for a restock now')
      .trigger('click')
    await flushPromises()

    expect(askForWork).toHaveBeenCalledTimes(1)
    expect(askForWork).toHaveBeenCalledWith('c-sample', { memberId: 'ceo', type: 'inv.restock' })
    expect(wrapper.text()).not.toContain('runs out today')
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
    expect(panel('Needs you')).toBeUndefined()
    expect(calm().text()).toBe('Needs you: Nothing needs you right now.')
    expect(panel('Team today').text()).toContain('Ordered 2 items.')
    expect(getOverview.mock.calls.length).toBeGreaterThan(numbersAsked)
  })

  it('tells what was done without asking, until the owner has seen it', async () => {
    const done = { status: 'by_rule', rule: 'report', decided_at: '2026-12-14T04:00:00Z' }
    server.told = [
      makeApproval({ ...done, id: 'b1', outcome: { headline: 'Ordered 10 kg of wax.' } }),
    ]
    await mountView()
    expect(panel('Done without asking you').text()).toContain('Ordered 10 kg of wax.')
    expect(panel('Done without asking you').text()).toContain('Aditi, ')

    // Something new was done while the owner was reading
    const newer = makeApproval({ ...done, id: 'b2', outcome: { headline: 'Ordered 20 jars.' } })
    markSeen.mockImplementation(async () => (server.told = [newer]))
    const press = () =>
      wrapper.findAll('button').find((b) => b.text() === 'I have seen this').trigger('click')
    await press()
    await flushPromises()

    expect(markSeen).toHaveBeenCalledWith('c-sample', ['b1'])
    expect(panel('Done without asking you').text()).toContain('Ordered 20 jars.')
    markSeen.mockImplementation(async () => (server.told = []))
    await press()
    await flushPromises()
    expect(panel('Done without asking you')).toBeUndefined()
  })

  it('does not ask for it when a member of the staff looks', async () => {
    useSessionStore().selectCompany('c-real')
    await mountView()

    expect(listTold).not.toHaveBeenCalled()
  })

  it('hires somebody, or nobody, from here', async () => {
    server.needs_you = [makeTask({ id: 'r1', status: 'waiting_approval', member_id: 'ceo' })]
    server.approvals = [makeHire()]
    const router = await mountView()
    const teamAsked = getOrgGraph.mock.calls.length

    server.needs_you = []
    server.approvals = []
    const headline = 'Priya joined the team as Payments Clerk, on probation.'
    decide.mockResolvedValue(makeHire({ status: 'approved', outcome: { headline } }))
    const press = (label) =>
      wrapper.findAll('button').find((b) => b.text() === label).trigger('click')
    await press('Hire Priya')
    await flushPromises()

    expect(wrapper.text()).toContain(headline)
    expect(getOrgGraph.mock.calls.length).toBe(teamAsked + 1)
    await press('See it again')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ task: 'r1' })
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

  it('says what happens after a change, until the new request is there', async () => {
    server.needs_you = [makeTask({ id: 'r1', status: 'waiting_approval', member_id: 'ceo' })]
    server.approvals = [makeApproval()]
    await mountView()
    const card = panel('Needs you')
    const press = async (label) => {
      await card.findAll('button').find((b) => b.text() === label).trigger('click')
      await flushPromises()
    }
    await press('Change')
    await card.find('textarea').setValue('Half the wax')

    server.needs_you = []
    server.approvals = []
    server.today = [makeTask({ id: 'r1', status: 'waiting_children', headline: null })]
    decide.mockResolvedValue(makeApproval({ status: 'changed', reason: 'Half the wax' }))
    await card.find('form').trigger('submit')
    await flushPromises()

    expect(wrapper.text()).toContain(
      'Nothing was ordered. Aditi is preparing a new request for you.',
    )

    server.today = [makeTask({ id: 'r1', status: 'waiting_approval', headline: null })]
    server.needs_you = server.today
    server.approvals = [makeApproval({ id: 'a2', round: 2 })]
    await vi.advanceTimersByTimeAsync(3000)
    await flushPromises()

    expect(wrapper.text()).not.toContain('is preparing a new request')
    expect(panel('Needs you').text()).toContain('This is a new version of an earlier request.')
  })

  it('tells why nothing follows', async () => {
    server.needs_you = [makeTask({ id: 'r1', status: 'waiting_approval', member_id: 'ceo' })]
    server.approvals = [makeApproval()]
    await mountView()

    server.needs_you = []
    server.approvals = []
    const told = 'You said no. Nothing was done.'
    server.today = [makeTask({ id: 'r1', status: 'cancelled', status_reason: told })]
    decide.mockResolvedValue(makeApproval({ status: 'rejected' }))
    const button = (label) =>
      panel('Needs you').findAll('button').find((b) => b.text() === label)
    await button('Reject').trigger('click')
    await flushPromises()
    await panel('Needs you').find('form').trigger('submit')
    await flushPromises()

    expect(wrapper.find('[aria-live]').text()).toBe(told)
  })

  it('keeps what needs the owner away from the staff', async () => {
    const [owner] = ME.memberships
    useSessionStore().memberships = [{ ...owner, role: 'staff' }]
    server.needs_you = [makeTask({ id: 'r1', status: 'waiting_approval', headline: null })]

    await mountView()

    expect(listWaitingApprovals).not.toHaveBeenCalled()
    expect(wrapper.text()).not.toContain('Needs you:')
    expect(panel('Needs you')).toBeUndefined()
  })

  it('shows only the last things the team did, and leads to the office', async () => {
    server.today = ['t1', 't2', 't3', 't4', 't5', 't6'].map((id) =>
      makeTask({ id, headline: `Result ${id}.` }),
    )
    const router = await mountView()

    expect(panel('Team today').findAll('li')).toHaveLength(4)
    expect(panel('Team today').text()).not.toContain('Result t5.')
    const link = panel('Team today').findAll('a').find((a) => a.text().includes('the office'))
    await link.trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.name).toBe('office')
  })

  it('marks what needs the owner', async () => {
    server.needs_you = [makeTask({ id: 't2', status: 'needs_help' })]
    await mountView()

    expect(wrapper.find('.needs-you.urgent').exists()).toBe(true)
  })

  it('says so when there is nothing', async () => {
    await mountView()

    expect(calm().text()).toBe('Needs you: Nothing needs you right now.')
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
    expect(calm().text()).toContain('Nothing needs you right now.')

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

describe("today's brief", () => {
  const BRIEF = {
    task_id: 'b1',
    headline: 'Priya asks you to remind a customer.',
    advice: 'Look at it first.',
    written_at: '2026-12-13T02:30:20Z',
  }

  it('stands on the home screen and opens the rest', async () => {
    getOverview.mockResolvedValue({ currency: 'INR', key_numbers: [], brief: BRIEF })
    const router = await mountView()

    const brief = panel("Today's brief")
    expect(brief.text()).toContain('Priya asks you to remind a customer.')
    expect(brief.text()).toContain('Look at it first.')
    await brief.find('button').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ task: 'b1' })
  })

  it('says when the next one comes, or that none comes', async () => {
    getOverview.mockResolvedValue({
      currency: 'INR',
      key_numbers: [],
      brief: null,
      next_brief_at: '2031-01-06T02:30:00Z',
    })
    await mountView()
    expect(panel("Today's brief").text()).toContain('The next one comes on 6 Jan')
    wrapper.unmount()

    getOverview.mockResolvedValue({ currency: 'INR', key_numbers: [], brief: null })
    await mountView()
    expect(panel("Today's brief").text()).toContain('Nobody writes a morning brief')
  })

  it('is not for staff', async () => {
    useSessionStore().selectCompany('c-real')
    await mountView()
    expect(panel("Today's brief")).toBeUndefined()
  })
})
