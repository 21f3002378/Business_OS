import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory } from 'vue-router'

import * as authApi from '@/api/auth.js'
import { ApiError } from '@/api/client.js'
import { createAppRouter } from '@/router.js'

import { ME } from './helpers.js'

vi.mock('@/api/auth.js', () => ({ getMe: vi.fn(), login: vi.fn(), logout: vi.fn() }))

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
  setActivePinia(createPinia())
})

const OWNER_PAGES = [
  ['/money', 'money'],
  ['/money/numbers', 'numbers'],
  ['/control/decisions', 'decisions'],
  ['/control/rules', 'rules'],
  ['/control/workflows', 'workflows'],
  ['/control/team/own', 'own-post'],
  ['/control/team/own/own_1', 'own-post'],
  ['/control/this-company', 'this-company'],
]

async function visit(path) {
  const router = createAppRouter(createMemoryHistory())
  await router.push(path)
  return router.currentRoute.value
}

describe('route guards', () => {
  it('sends a logged-out visitor to the login page and remembers where they were going', async () => {
    authApi.getMe.mockRejectedValue(new ApiError(401, 'unauthenticated', 'Please log in.'))

    const route = await visit('/office?member=ravi')

    expect(route.name).toBe('login')
    expect(route.query.redirect).toBe('/office?member=ravi')
  })

  it('keeps the login link clean when the visitor was going home', async () => {
    authApi.getMe.mockRejectedValue(new ApiError(401, 'unauthenticated', 'Please log in.'))

    const route = await visit('/')

    expect(route.name).toBe('login')
    expect(route.query).toEqual({})
  })

  it('lets a member open the office', async () => {
    authApi.getMe.mockResolvedValue(ME)

    expect((await visit('/office')).name).toBe('office')
  })

  it('leads the old addresses to the new pages', async () => {
    authApi.getMe.mockResolvedValue(ME)

    expect((await visit('/control/lists')).name).toBe('lists')

    const company = await visit('/company?member=ravi')
    expect(company.name).toBe('office')
    expect(company.query).toEqual({ member: 'ravi' })
    const employees = await visit('/employees?member=ravi')
    expect(employees.name).toBe('office')
    expect(employees.query).toEqual({ member: 'ravi', view: 'list' })
    expect((await visit('/decisions')).path).toBe('/control/decisions')
    expect((await visit('/rules')).path).toBe('/control/rules')
    expect((await visit('/control')).name).toBe('decisions')
  })

  it('opens Stock only with the inventory pack, and some pages only for the owner', async () => {
    authApi.getMe.mockResolvedValue(ME)
    expect((await visit('/stock')).name).toBe('stock')
    for (const [path, name] of OWNER_PAGES) {
      expect((await visit(path)).name).toBe(name)
    }

    setActivePinia(createPinia())
    authApi.getMe.mockResolvedValue({ ...ME, memberships: [ME.memberships[1]] })
    expect((await visit('/stock')).name).toBe('home')
    for (const [path] of OWNER_PAGES) {
      expect((await visit(path)).name).toBe('home')
    }
  })

  it('opens Clients only for the owner of a business that sells its work', async () => {
    const visitAs = (changes) => {
      setActivePinia(createPinia())
      authApi.getMe.mockResolvedValue({
        ...ME,
        memberships: [{ ...ME.memberships[0], ...changes }],
      })
      return visit('/clients')
    }
    expect((await visitAs({ packs: ['client_work'] })).name).toBe('clients')
    expect((await visitAs({ packs: ['client_work'], role: 'staff' })).name).toBe('home')
    expect((await visitAs({ packs: ['inventory'] })).name).toBe('home')
  })

  it('opens Posts only for the owner of a company with the social team (S46-11)', async () => {
    const visitAs = (changes) => {
      setActivePinia(createPinia())
      authApi.getMe.mockResolvedValue({
        ...ME,
        memberships: [{ ...ME.memberships[0], ...changes }],
      })
      return visit('/social')
    }
    expect((await visitAs({ packs: ['social'] })).name).toBe('social')
    expect((await visitAs({ packs: ['social'], role: 'staff' })).name).toBe('home')
    expect((await visitAs({ packs: ['inventory'] })).name).toBe('home')
  })

  it('sends a user without a company to the home page to create one', async () => {
    authApi.getMe.mockResolvedValue({ user: ME.user, memberships: [] })

    expect((await visit('/office')).name).toBe('home')
  })

  it('sends a logged-in user away from the login page', async () => {
    authApi.getMe.mockResolvedValue(ME)

    expect((await visit('/login?redirect=/office')).name).toBe('office')
    expect((await visit('/login?redirect=https://example.com')).name).toBe('home')
  })

  it('shows a clear page when the server cannot be reached', async () => {
    authApi.getMe.mockRejectedValue(new ApiError(0, 'network_error', 'Cannot be reached.'))

    const route = await visit('/office')

    expect(route.name).toBe('unavailable')
    expect(route.query.redirect).toBe('/office')
  })

  it('shows the not-found page for unknown paths', async () => {
    authApi.getMe.mockResolvedValue(ME)

    expect((await visit('/no/such/page')).name).toBe('not-found')
  })
})

describe('/admin', () => {
  it('leads to the control room', async () => {
    const { routes } = await import('@/router.js')
    const route = routes.find((each) => each.path === '/admin')
    expect(route.redirect).toEqual({ name: 'control-room' })
  })
})

