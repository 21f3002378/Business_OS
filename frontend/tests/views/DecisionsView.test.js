import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ApiError } from '@/api/client.js'
import { getOrgGraph } from '@/api/companies.js'
import { listDecisions } from '@/api/control.js'
import { doProposal, listProposals } from '@/api/management.js'
import { useSessionStore } from '@/stores/session.js'
import DecisionsView from '@/views/DecisionsView.vue'

import { makeApproval, makeHire, ME, ORG_GRAPH } from '../helpers.js'

vi.mock('@/api/companies.js', () => ({ getOrgGraph: vi.fn() }))
vi.mock('@/api/management.js', () => ({
  listProposals: vi.fn(),
  doProposal: vi.fn(),
  notNow: vi.fn(),
  later: vi.fn(),
  lookNow: vi.fn(),
  startWeeklyLook: vi.fn(),
}))
vi.mock('@/api/control.js', () => ({
  getRules: vi.fn(),
  listDecisions: vi.fn(),
  setRule: vi.fn(),
}))

let wrapper

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = ME.user
  session.memberships = ME.memberships
  getOrgGraph.mockResolvedValue(ORG_GRAPH)
  listProposals.mockResolvedValue({ proposals: [], has_weekly_look: true })
})

afterEach(() => wrapper?.unmount())

const text = () => wrapper.text().replace(/\s+/g, ' ')
const button = (label) => wrapper.findAll('button').find((b) => b.text() === label)

let router

async function show() {
  router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/', component: DecisionsView }],
  })
  await router.push('/')
  wrapper = mount(DecisionsView, { global: { plugins: [PrimeVue, router] } })
  await flushPromises()
}

const closed = (make, changes) => make({ decided_at: '2026-12-13T06:00:00Z', ...changes })

describe('past decisions', () => {
  it('tells what was decided, in the owner’s words, and what came of it', async () => {
    listDecisions.mockResolvedValue({
      items: [
        closed(makeHire, { id: 'a3', status: 'rejected', reason: 'Not now' }),
        closed(makeApproval, {
          id: 'a2',
          task_id: 't7',
          status: 'approved',
          outcome: { headline: 'Ordered 2 items.' },
        }),
      ],
      nextCursor: null,
    })
    await show()

    const [first, second] = wrapper.findAll('li').map((li) => li.text().replace(/\s+/g, ' '))
    expect(first).toContain('Hire Priya as Payments Clerk.')
    expect(first).toContain('You said no. Nobody was hired.')
    expect(first).toContain('Not now')
    expect(second).toContain('You approved this. Ordered 2 items.')
    expect(second).toContain('Aditi asked')

    await wrapper.findAll('li')[1].find('button').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ task: 't7' })
  })

  it('adds older ones below', async () => {
    listDecisions.mockResolvedValueOnce({
      items: [closed(makeApproval, { id: 'a2', status: 'expired' })],
      nextCursor: 'more',
    })
    await show()
    listDecisions.mockResolvedValueOnce({
      items: [closed(makeApproval, { id: 'a1', status: 'changed', reason: 'Half' })],
      nextCursor: null,
    })

    await button('Show more').trigger('click')
    await flushPromises()

    expect(wrapper.findAll('li')).toHaveLength(2)
    expect(text()).toContain('Nobody answered in time. Nothing was ordered.')
    expect(button('Show more')).toBeUndefined()
  })

  it('says when there are none, and when they cannot be loaded', async () => {
    listDecisions.mockResolvedValue({ items: [], nextCursor: null })
    await show()
    expect(text()).toContain('You have not decided anything here yet.')
    wrapper.unmount()

    setActivePinia(createPinia())
    useSessionStore().memberships = ME.memberships
    listDecisions.mockRejectedValue(new ApiError(0, 'network_error', 'Cannot be reached.'))
    await show()
    expect(text()).toContain('Cannot be reached.')
  })
})

describe('the CEO’s cards (S45-06)', () => {
  const SWITCH = {
    id: 'p2',
    kind: 'switch_on',
    target: 'sales.follow_up',
    title: 'Switch on the follow-up of open quotes',
    reasons: ['4 quotes waited more than 3 days this week.'],
    credits_a_month: null,
    value: null,
    by_code: false,
    week_of: '2026-12-21',
    state: 'open',
    later: false,
    button: 'Switch it on',
    opens: null,
    created_at: '2026-12-21T04:30:00Z',
  }

  it('shows the open cards at the top as "From Aditi this week", and a switch switches', async () => {
    listDecisions.mockResolvedValue({ items: [], nextCursor: null })
    getOrgGraph.mockResolvedValue({
      ...ORG_GRAPH,
      members: ORG_GRAPH.members.map((each) =>
        each.id === 'ceo' ? { ...each, owner_contact: true } : each,
      ),
    })
    listProposals.mockResolvedValue({ proposals: [SWITCH], has_weekly_look: true })
    doProposal.mockResolvedValue({ proposal: SWITCH, done: true, opens: null, target: SWITCH.target })
    await show()
    expect(text()).toContain('From Aditi this week')
    expect(text()).toContain('Switch on the follow-up of open quotes')

    await button('Switch it on').trigger('click')
    await flushPromises()
    expect(doProposal).toHaveBeenCalledWith('c-sample', 'p2')
    expect(text()).toContain('Nothing open from Aditi this week.')
  })

  it('shows nothing of them to staff', async () => {
    listDecisions.mockResolvedValue({ items: [], nextCursor: null })
    useSessionStore().selectCompany('c-real')
    await show()
    expect(listProposals).not.toHaveBeenCalled()
    expect(text()).not.toContain('this week')
    expect(button('Look now')).toBeUndefined()
  })
})
