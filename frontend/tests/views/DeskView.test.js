import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { getOrgGraph } from '@/api/companies.js'
import { getDesk, getProfile } from '@/api/members.js'
import { getOwnPost } from '@/api/ownPosts.js'
import { listTasks } from '@/api/tasks.js'
import { useSessionStore } from '@/stores/session.js'
import DeskView from '@/views/DeskView.vue'

import { ME, ORG_GRAPH } from '../helpers.js'
import { ownCard } from '../ownPosts.js'

vi.mock('@/api/companies.js', () => ({ getOrgGraph: vi.fn() }))
vi.mock('@/api/members.js', () => ({ getDesk: vi.fn(), getProfile: vi.fn() }))
vi.mock('@/api/tasks.js', () => ({ listTasks: vi.fn(), askForWork: vi.fn(), getTask: vi.fn() }))
vi.mock('@/api/ownPosts.js', () => ({ getOwnPost: vi.fn() }))
const push = vi.fn()
vi.mock('vue-router', async (original) => ({
  ...(await original()),
  useRoute: () => ({ params: { memberId: 'isha' }, query: {} }),
  useRouter: () => ({ push, replace: vi.fn() }),
}))

const desk = (changes = {}) => ({
  member_id: 'isha',
  name: 'Isha',
  title: 'Inventory Manager',
  kind: 'ai',
  status: 'active',
  owner_contact: false,
  department: 'Inventory',
  boss: 'Aditi',
  up: [
    { at: '2026-12-15T08:00:00Z', kind: 'reported', who: 'Isha', text: 'Soy wax is low.', task_id: 't1' },
  ],
  down: [],
  use: { calls: 12, tokens: 3400, credits: 0, credits_on: false },
  ...changes,
})

let wrapper
const show = async () => {
  wrapper = mount(DeskView, {
    global: { plugins: [PrimeVue], stubs: { RouterLink: RouterLinkStub, TaskLine: true } },
  })
  await flushPromises()
}
const tab = (label) => wrapper.findAll('.tabs button').find((b) => b.text() === label)

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = ME.user
  session.memberships = ME.memberships
  getOrgGraph.mockResolvedValue(ORG_GRAPH)
  getDesk.mockResolvedValue(desk())
  getProfile.mockResolvedValue({ responsibilities: ['Count the stock.'], may_use: [], out_of_scope: [] })
  listTasks.mockResolvedValue({ items: [], nextCursor: null })
})
afterEach(() => wrapper?.unmount())

describe('the desk of an employee', () => {
  it('shows who it is and what the month was', async () => {
    await show()
    expect(wrapper.text()).toContain('Isha')
    expect(wrapper.text()).toContain('Reports to Aditi')
    expect(wrapper.text()).toContain('This month: 12 AI calls')
  })

  it('shows what was reported to the boss', async () => {
    await show()
    await tab('With Aditi').trigger('click')
    expect(wrapper.text()).toContain('Soy wax is low.')
  })

  it('says so when nothing was passed on', async () => {
    await show()
    await tab('With the team').trigger('click')
    expect(wrapper.text()).toContain('Nothing passed on yet.')
  })

  it('shows the job', async () => {
    await show()
    await tab('Job').trigger('click')
    expect(wrapper.text()).toContain('Count the stock.')
  })

  it('searches the work on the server', async () => {
    await show()
    await wrapper.find('input[type="search"]').setValue('report')
    await wrapper.find('form.search').trigger('submit')
    expect(listTasks).toHaveBeenLastCalledWith('c-sample', {
      memberId: 'isha',
      q: 'report',
      cursor: null,
    })
  })

  it('has no trace for staff', async () => {
    useSessionStore().selectCompany('c-real')
    await show()
    expect(tab('What the AI did')).toBeUndefined()
  })

  it('gives an own post a box for a message, asked through the CEO (S47-09)', async () => {
    // An earlier test may have chosen the company where this login is staff
    useSessionStore().selectedCompanyId = 'c-sample'
    getOrgGraph.mockResolvedValue({
      ...ORG_GRAPH,
      members: ORG_GRAPH.members.map((each) =>
        each.id === 'isha' ? { ...each, role_key: 'own_1' } : { ...each, owner_contact: each.id === 'ceo' },
      ),
    })
    getOwnPost.mockResolvedValue(ownCard({ in_use_version: 1 }))
    await show()
    // The org chart comes after the desk; the box then reads the post
    await flushPromises()
    expect(getOwnPost).toHaveBeenCalledWith('c-sample', 'own_1')
    expect(wrapper.text()).toContain('Give it a message')
    expect(wrapper.findAll('button').some((b) => b.text() === 'Ask Aditi to give it this')).toBe(true)
  })

  it('has no message box on the desk of a post that is not an own post', async () => {
    await show()
    expect(wrapper.text()).not.toContain('Give it a message')
    expect(getOwnPost).not.toHaveBeenCalled()
  })
})
