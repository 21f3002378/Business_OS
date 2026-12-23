/** S45-12: the room of a team shows the work asked of it and the work it asked of others. */
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { listInternalOrders } from '@/api/clientWork.js'
import BetweenTeams from '@/components/office/BetweenTeams.vue'

vi.mock('@/api/clientWork.js', () => ({ listInternalOrders: vi.fn() }))

const who = (name, team, teamId) => ({
  member_id: name ? `m-${name}` : null,
  name,
  title: null,
  team_id: teamId,
  team,
})

/** Dev of the Studio asked the shorts team; the owner asked the Studio. */
const ORDERS = [
  {
    enquiry_id: 'e1',
    title: 'Short clips from the talk',
    stage: 'job',
    asked_on: '2026-12-22',
    for_team: who('Riya', 'Shorts', 'd-shorts'),
    asked_by: who('Dev', 'Studio', 'd-studio'),
    by_owner: false,
    known: true,
  },
  {
    enquiry_id: 'e2',
    title: 'A new cover picture',
    stage: 'finished',
    asked_on: '2026-12-20',
    for_team: who('Dev', 'Studio', 'd-studio'),
    asked_by: who(null, null, null),
    by_owner: true,
    known: true,
  },
]

async function room(departmentId) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'office', component: { template: '<p />' } },
      { path: '/clients', name: 'clients', component: { template: '<p />' } },
    ],
  })
  await router.push('/')
  const wrapper = mount(BetweenTeams, {
    props: { companyId: 'c1', departmentId },
    global: { plugins: [PrimeVue, router] },
  })
  await flushPromises()
  return wrapper
}

beforeEach(() => {
  vi.resetAllMocks()
  listInternalOrders.mockResolvedValue({ orders: ORDERS })
})

describe('Between teams in a room', () => {
  it('shows what was asked of the team and what it asked, with who asked', async () => {
    const wrapper = await room('d-studio')

    expect(listInternalOrders).toHaveBeenCalledWith('c1', 'd-studio')
    const [of, by] = wrapper.findAll('h4').map((each) => each.text())
    expect([of, by]).toEqual(['Asked of this team', 'Asked by this team'])
    const text = wrapper.text()
    expect(text).toContain('A new cover picture')
    expect(text).toContain('Asked by you for the Studio team')
    expect(text).toContain('Short clips from the talk')
    expect(text).toContain('Asked by Dev (Studio) for the Shorts team')
    expect(text).toContain('Job is running')
    expect(text).toContain('Work is done')
  })

  it('opens the order on the Clients page', async () => {
    const wrapper = await room('d-shorts')

    expect(wrapper.findAll('h4').map((each) => each.text())).toEqual(['Asked of this team'])
    expect(wrapper.get('a').attributes('href')).toBe('/clients#enquiry-e1')
  })

  it('shows nothing in a room that has no work between teams', async () => {
    const wrapper = await room('d-other')

    expect(wrapper.find('section').exists()).toBe(false)
  })

  it('says so when the list could not be loaded', async () => {
    listInternalOrders.mockRejectedValue(new Error('down'))
    const wrapper = await room('d-studio')

    expect(wrapper.text()).toContain('The work between teams could not be loaded.')
  })
})
