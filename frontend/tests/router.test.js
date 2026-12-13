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

async function visit(path) {
  const router = createAppRouter(createMemoryHistory())
  await router.push(path)
  return router.currentRoute.value
}

describe('route guards', () => {
  it('sends a logged-out visitor to the login page and remembers where they were going', async () => {
    authApi.getMe.mockRejectedValue(new ApiError(401, 'unauthenticated', 'Please log in.'))

    const route = await visit('/company?member=ravi')

    expect(route.name).toBe('login')
    expect(route.query.redirect).toBe('/company?member=ravi')
  })

  it('keeps the login link clean when the visitor was going home', async () => {
    authApi.getMe.mockRejectedValue(new ApiError(401, 'unauthenticated', 'Please log in.'))

    const route = await visit('/')

    expect(route.name).toBe('login')
    expect(route.query).toEqual({})
  })

  it('lets a member open the company view', async () => {
    authApi.getMe.mockResolvedValue(ME)

    expect((await visit('/company')).name).toBe('company')
  })

  it('opens Stock only with the inventory pack, and some pages only for the owner', async () => {
    authApi.getMe.mockResolvedValue(ME)
    expect((await visit('/stock')).name).toBe('stock')
    for (const name of ['money', 'decisions', 'rules']) {
      expect((await visit(`/${name}`)).name).toBe(name)
    }

    setActivePinia(createPinia())
    authApi.getMe.mockResolvedValue({ ...ME, memberships: [ME.memberships[1]] })
    expect((await visit('/stock')).name).toBe('overview')
    for (const name of ['money', 'decisions', 'rules']) {
      expect((await visit(`/${name}`)).name).toBe('overview')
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
    expect((await visitAs({ packs: ['client_work'], role: 'staff' })).name).toBe('overview')
    expect((await visitAs({ packs: ['inventory'] })).name).toBe('overview')
  })

  it('sends a user without a company to the overview to create one', async () => {
    authApi.getMe.mockResolvedValue({ user: ME.user, memberships: [] })

    expect((await visit('/employees')).name).toBe('overview')
  })

  it('sends a logged-in user away from the login page', async () => {
    authApi.getMe.mockResolvedValue(ME)

    expect((await visit('/login?redirect=/employees')).name).toBe('employees')
    expect((await visit('/login?redirect=https://example.com')).name).toBe('overview')
  })

  it('shows a clear page when the server cannot be reached', async () => {
    authApi.getMe.mockRejectedValue(new ApiError(0, 'network_error', 'Cannot be reached.'))

    const route = await visit('/company')

    expect(route.name).toBe('unavailable')
    expect(route.query.redirect).toBe('/company')
  })

  it('shows the not-found page for unknown paths', async () => {
    authApi.getMe.mockResolvedValue(ME)

    expect((await visit('/no/such/page')).name).toBe('not-found')
  })
})
