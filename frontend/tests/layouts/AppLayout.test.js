import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { getOrgGraph } from '@/api/companies.js'
import { getTask } from '@/api/tasks.js'
import AppLayout from '@/layouts/AppLayout.vue'
import { useSessionStore } from '@/stores/session.js'

import { ME } from '../helpers.js'

vi.mock('@/api/companies.js', () => ({ getOrgGraph: vi.fn() }))
vi.mock('@/api/tasks.js', () => ({ getTask: vi.fn(), listTasks: vi.fn(), retryTask: vi.fn() }))

const page = { template: '<p>page</p>' }
const names = ['overview', 'company', 'employees', 'new-company', 'login']

let session

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
  setActivePinia(createPinia())
  session = useSessionStore()
  session.user = ME.user
  session.memberships = ME.memberships
})

async function mountLayout(path) {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      ...names.map((name) => ({ path: `/${name}`, name, component: page })),
      ...['money', 'decisions', 'rules'].map((name) => ({
        path: `/${name}`,
        name,
        component: page,
        meta: { needsOwner: true },
      })),
      { path: '/stock', name: 'stock', component: page, meta: { needsPack: 'inventory' } },
      { path: '/clients', name: 'clients', component: page, meta: { needsPack: 'client_work' } },
    ],
  })
  await router.push(path)
  const wrapper = mount(AppLayout, { global: { plugins: [PrimeVue, router] } })
  return { router, links: () => wrapper.findAll('.app-nav a').map((link) => link.text()) }
}

describe('navigation', () => {
  it('shows Stock only with the inventory pack, and some pages only to the owner', async () => {
    const { links } = await mountLayout('/overview')
    expect(links()).toEqual([
      'Overview',
      'Company',
      'Employees',
      'Money',
      'Stock',
      'Decisions',
      'Rules',
    ])

    session.selectCompany('c-real')
    await flushPromises()

    expect(links()).toEqual(['Overview', 'Company', 'Employees'])
  })

  it('shows Clients to an owner whose business sells its work', async () => {
    session.memberships = [{ ...ME.memberships[0], packs: ['client_work'] }]
    const { links } = await mountLayout('/overview')
    expect(links()).toContain('Clients')
    expect(links()).not.toContain('Stock')

    session.memberships = [{ ...ME.memberships[0], role: 'staff', packs: ['client_work'] }]
    await flushPromises()
    expect(links()).not.toContain('Clients')
  })

  it.each(['/stock', '/money'])('leaves %s when it is not for the next company', async (path) => {
    const { router } = await mountLayout(path)

    session.selectCompany('c-real')
    await flushPromises()

    expect(router.currentRoute.value.name).toBe('overview')
  })

  it('closes a task of the company that is no longer on screen', async () => {
    getTask.mockReturnValue(new Promise(() => {}))
    getOrgGraph.mockReturnValue(new Promise(() => {}))
    const { router } = await mountLayout('/employees?task=t1')
    expect(getTask).toHaveBeenCalledWith('c-sample', 't1')

    session.selectCompany('c-real')
    await flushPromises()

    expect(router.currentRoute.value.query).toEqual({})
    expect(getTask).toHaveBeenCalledTimes(1)
  })

  it('stays on a page that every company has', async () => {
    const { router } = await mountLayout('/employees')

    session.selectCompany('c-real')
    await flushPromises()

    expect(router.currentRoute.value.name).toBe('employees')
  })
})
