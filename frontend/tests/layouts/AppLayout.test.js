import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { getOrgGraph } from '@/api/companies.js'
import { getTask } from '@/api/tasks.js'
import AppLayout from '@/layouts/AppLayout.vue'
import { useSessionStore } from '@/stores/session.js'
import { useTalkStore } from '@/stores/talk.js'

import { ME } from '../helpers.js'

vi.mock('@/api/companies.js', () => ({ getOrgGraph: vi.fn() }))
vi.mock('@/api/talk.js', () => ({ getTalk: vi.fn(() => new Promise(() => {})) }))
vi.mock('@/api/tasks.js', () => ({ getTask: vi.fn(), listTasks: vi.fn(), retryTask: vi.fn() }))

const page = { template: '<p>page</p>' }
const names = ['home', 'office', 'chat', 'my-work', 'new-company', 'login']

let session
let wrapper

// The account menu listens on the whole page
afterEach(() => wrapper?.unmount())

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
  sessionStorage.clear()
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
      ...['money', 'control'].map((name) => ({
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
  wrapper = mount(AppLayout, { global: { plugins: [PrimeVue, router] } })
  const texts = (selector) => wrapper.findAll(selector).map((link) => link.text())
  return {
    wrapper,
    router,
    links: () => texts('.app-nav a'),
    atTheBottom: () => texts('.bottom-bar a, .bottom-bar button'),
  }
}

describe('navigation', () => {
  it('shows Stock only with the inventory pack, and some pages only to the owner', async () => {
    const { links } = await mountLayout('/home')
    expect(links()).toEqual(['Home', 'Office', 'Chat', 'Money', 'Stock', 'Control'])

    session.selectCompany('c-real')
    await flushPromises()

    expect(links()).toEqual(['Home', 'Office', 'Chat', 'My work'])
  })

  it('shows Clients to an owner whose business sells its work', async () => {
    session.memberships = [{ ...ME.memberships[0], packs: ['client_work'] }]
    const { links } = await mountLayout('/home')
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

    expect(router.currentRoute.value.name).toBe('home')
  })

  it('closes a task of the company that is no longer on screen', async () => {
    getTask.mockReturnValue(new Promise(() => {}))
    getOrgGraph.mockReturnValue(new Promise(() => {}))
    const { router } = await mountLayout('/office?task=t1')
    expect(getTask).toHaveBeenCalledWith('c-sample', 't1')

    session.selectCompany('c-real')
    await flushPromises()

    expect(router.currentRoute.value.query).toEqual({})
    expect(getTask).toHaveBeenCalledTimes(1)
  })

  it('stays on a page that every company has', async () => {
    const { router } = await mountLayout('/office')

    session.selectCompany('c-real')
    await flushPromises()

    expect(router.currentRoute.value.name).toBe('office')
  })
})

describe('the page on screen', () => {
  it.each([
    ['/home', 'Home'],
    ['/office', 'Office'],
  ])('is the only one marked: %s', async (path, label) => {
    const { wrapper } = await mountLayout(path)

    for (const bar of ['.app-nav a.here', '.bottom-bar a.here']) {
      expect(wrapper.findAll(bar).map((link) => link.text())).toEqual([label])
    }
  })
})

describe('on a phone', () => {
  it('keeps the pages needed most at the bottom and the others behind Menu', async () => {
    const { wrapper, atTheBottom } = await mountLayout('/home')
    // The owner asks from the middle of the bar (decision D100)
    expect(atTheBottom()).toEqual(['Home', 'Office', 'Ask', 'Money', 'Menu'])

    await wrapper.get('.bottom-bar [data-opens-account]').trigger('click')

    const more = wrapper.findAll('.more-pages a').map((link) => link.text())
    expect(more).toEqual(['Chat', 'Stock', 'Control'])
  })

  it('gives the staff their own work in place of the money', async () => {
    session.memberships = [{ ...ME.memberships[0], role: 'staff', packs: ['inventory'] }]
    const { atTheBottom } = await mountLayout('/home')

    expect(atTheBottom()).toEqual(['Home', 'Office', 'My work', 'Menu'])
  })

  it('opens the talk from the middle of the bar and closes it with a page', async () => {
    const { wrapper } = await mountLayout('/home')
    const talk = useTalkStore()

    await wrapper.get('.bottom-bar .ask').trigger('click')
    expect(talk.open).toBe(true)

    await wrapper.get('.bottom-bar a').trigger('click')
    expect(talk.open).toBe(false)
  })
})

describe('the account menu', () => {
  const dialog = () => wrapper.find('[role="dialog"]')
  const opener = () => wrapper.get('.top-company')

  it('lists the companies and switches to another one', async () => {
    await mountLayout('/home')
    expect(dialog().exists()).toBe(false)
    expect(opener().text()).toContain(ME.memberships[0].company_name)

    await opener().trigger('click')
    expect(opener().attributes('aria-expanded')).toBe('true')
    expect(dialog().text()).toContain('Add company')
    expect(dialog().text()).toContain(ME.user.email)
    const rows = dialog().findAll('.company')
    expect(rows).toHaveLength(ME.memberships.length)
    await rows[1].trigger('click')

    expect(session.currentCompanyId).toBe('c-real')
    expect(dialog().exists()).toBe(false)
  })

  it('closes with Escape', async () => {
    await mountLayout('/home')
    await opener().trigger('click')

    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()

    expect(dialog().exists()).toBe(false)
  })
})

describe('the window with the CEO across pages (S29-04)', () => {
  const narrow = (isNarrow) =>
    vi.spyOn(window, 'matchMedia').mockImplementation((query) => ({
      matches: isNarrow && query.includes('max-width: 79.99rem'),
      media: query,
      addEventListener: () => {},
      removeEventListener: () => {},
      addListener: () => {},
      removeListener: () => {},
    }))
  afterEach(() => vi.restoreAllMocks())

  it('closes when another page opens on a screen where it would cover the page', async () => {
    narrow(true)
    const { router } = await mountLayout('/home')
    const talk = useTalkStore()
    talk.open = true

    await router.push('/office')
    await flushPromises()

    expect(talk.open).toBe(false)
  })

  it('stays open when only the query changes, for example a task opens', async () => {
    narrow(true)
    const { router } = await mountLayout('/home')
    const talk = useTalkStore()
    talk.open = true

    await router.push('/home?task=t1')
    await flushPromises()

    expect(talk.open).toBe(true)
  })

  it('stays open on a wide screen, where the page moves aside', async () => {
    narrow(false)
    const { router } = await mountLayout('/home')
    const talk = useTalkStore()
    talk.open = true

    await router.push('/office')
    await flushPromises()

    expect(talk.open).toBe(true)
  })
})

describe('the window with the CEO when a page is opened afresh', () => {
  it('is not opened again on a small screen, even if it was open before', async () => {
    sessionStorage.setItem('businessos.talk.open', 'yes')
    vi.spyOn(window, 'matchMedia').mockImplementation((query) => ({
      matches: query.includes('max-width: 79.99rem'),
      media: query,
      addEventListener: () => {},
      removeEventListener: () => {},
      addListener: () => {},
      removeListener: () => {},
    }))
    setActivePinia(createPinia())

    expect(useTalkStore().open).toBe(false)
    vi.restoreAllMocks()
  })
})
