import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import AppLayout from '@/layouts/AppLayout.vue'
import { useSessionStore } from '@/stores/session.js'

import { ME } from '../helpers.js'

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
      { path: '/money', name: 'money', component: page, meta: { needsOwner: true } },
      { path: '/stock', name: 'stock', component: page, meta: { needsPack: 'inventory' } },
    ],
  })
  await router.push(path)
  const wrapper = mount(AppLayout, { global: { plugins: [PrimeVue, router] } })
  return { router, links: () => wrapper.findAll('.app-nav a').map((link) => link.text()) }
}

describe('navigation', () => {
  it('shows Stock only with the inventory pack, and Money only to the owner', async () => {
    const { links } = await mountLayout('/overview')
    expect(links()).toEqual(['Overview', 'Company', 'Employees', 'Money', 'Stock'])

    session.selectCompany('c-real')
    await flushPromises()

    expect(links()).toEqual(['Overview', 'Company', 'Employees'])
  })

  it.each(['/stock', '/money'])('leaves %s when it is not for the next company', async (path) => {
    const { router } = await mountLayout(path)

    session.selectCompany('c-real')
    await flushPromises()

    expect(router.currentRoute.value.name).toBe('overview')
  })

  it('stays on a page that every company has', async () => {
    const { router } = await mountLayout('/employees')

    session.selectCompany('c-real')
    await flushPromises()

    expect(router.currentRoute.value.name).toBe('employees')
  })
})
