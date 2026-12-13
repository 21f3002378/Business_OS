import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as authApi from '@/api/auth.js'
import { ApiError } from '@/api/client.js'
import { COMPANY_STORAGE_KEY, useSessionStore } from '@/stores/session.js'

import { ME } from '../helpers.js'

vi.mock('@/api/auth.js', () => ({ getMe: vi.fn(), login: vi.fn(), logout: vi.fn() }))

const loggedOut = () => new ApiError(401, 'unauthenticated', 'Please log in to continue.')

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
  setActivePinia(createPinia())
})

describe('session store', () => {
  it('loads the user and opens their first company', async () => {
    authApi.getMe.mockResolvedValue(ME)
    const session = useSessionStore()

    await session.load()

    expect(session.loaded).toBe(true)
    expect(session.isLoggedIn).toBe(true)
    expect(session.user.email).toBe('owner@example.com')
    expect(session.currentCompanyId).toBe('c-sample')
    expect(session.currentMembership.is_sample).toBe(true)
  })

  it('reopens the company chosen last time', async () => {
    localStorage.setItem(COMPANY_STORAGE_KEY, 'c-real')
    authApi.getMe.mockResolvedValue(ME)
    const session = useSessionStore()

    await session.load()

    expect(session.currentCompanyId).toBe('c-real')
  })

  it('ignores a remembered company the user no longer belongs to', async () => {
    localStorage.setItem(COMPANY_STORAGE_KEY, 'someone-elses')
    authApi.getMe.mockResolvedValue(ME)
    const session = useSessionStore()

    await session.load()

    expect(session.currentCompanyId).toBe('c-sample')
  })

  it('has no current company when the user has none', async () => {
    authApi.getMe.mockResolvedValue({ user: ME.user, memberships: [] })
    const session = useSessionStore()

    await session.load()

    expect(session.isLoggedIn).toBe(true)
    expect(session.currentMembership).toBeNull()
    expect(session.currentCompanyId).toBeNull()
  })

  it('treats a 401 as logged out, not as a failure', async () => {
    authApi.getMe.mockRejectedValue(loggedOut())
    const session = useSessionStore()

    await session.load()

    expect(session.loaded).toBe(true)
    expect(session.isLoggedIn).toBe(false)
  })

  it('fails when the server cannot answer', async () => {
    authApi.getMe.mockRejectedValue(new ApiError(0, 'network_error', 'Cannot be reached.'))
    const session = useSessionStore()

    await expect(session.load()).rejects.toMatchObject({ code: 'network_error' })
    expect(session.loaded).toBe(false)
  })

  it('asks the server once, however many pages wait for it', async () => {
    authApi.getMe.mockResolvedValue(ME)
    const session = useSessionStore()

    await Promise.all([session.ensureLoaded(), session.ensureLoaded()])
    await session.ensureLoaded()

    expect(authApi.getMe).toHaveBeenCalledOnce()
  })

  it('asks again after a failed attempt', async () => {
    authApi.getMe.mockRejectedValueOnce(new ApiError(0, 'network_error', 'Down.'))
    authApi.getMe.mockResolvedValueOnce(ME)
    const session = useSessionStore()

    await expect(session.ensureLoaded()).rejects.toBeInstanceOf(ApiError)
    await session.ensureLoaded()

    expect(session.isLoggedIn).toBe(true)
  })

  it('logs in, then loads the user', async () => {
    authApi.login.mockResolvedValue({ user: ME.user })
    authApi.getMe.mockResolvedValue(ME)
    const session = useSessionStore()

    await session.login('owner@example.com', 'secret')

    expect(authApi.login).toHaveBeenCalledWith('owner@example.com', 'secret')
    expect(session.isLoggedIn).toBe(true)
  })

  it('does not log in when the server refuses', async () => {
    authApi.login.mockRejectedValue(
      new ApiError(400, 'login_failed', 'That email and password do not match.'),
    )
    const session = useSessionStore()

    await expect(session.login('owner@example.com', 'wrong')).rejects.toMatchObject({
      code: 'login_failed',
    })
    expect(authApi.getMe).not.toHaveBeenCalled()
    expect(session.isLoggedIn).toBe(false)
  })

  it('logs out and forgets the user and their company', async () => {
    authApi.getMe.mockResolvedValue(ME)
    authApi.logout.mockResolvedValue({})
    const session = useSessionStore()
    await session.load()
    session.selectCompany('c-real')

    await session.logout()

    expect(authApi.logout).toHaveBeenCalledOnce()
    expect(session.isLoggedIn).toBe(false)
    expect(session.memberships).toEqual([])
    expect(localStorage.getItem(COMPANY_STORAGE_KEY)).toBeNull()
  })

  it('counts a logout as done when the session had already ended', async () => {
    authApi.getMe.mockResolvedValue(ME)
    authApi.logout.mockRejectedValue(loggedOut())
    const session = useSessionStore()
    await session.load()

    await session.logout()

    expect(session.isLoggedIn).toBe(false)
  })

  it('stays logged in when the logout request fails', async () => {
    authApi.getMe.mockResolvedValue(ME)
    authApi.logout.mockRejectedValue(new ApiError(0, 'network_error', 'Down.'))
    const session = useSessionStore()
    await session.load()

    await expect(session.logout()).rejects.toBeInstanceOf(ApiError)
    expect(session.isLoggedIn).toBe(true)
  })

  it('remembers the chosen company', async () => {
    authApi.getMe.mockResolvedValue(ME)
    const session = useSessionStore()
    await session.load()

    session.selectCompany('c-real')

    expect(session.currentCompanyId).toBe('c-real')
    expect(localStorage.getItem(COMPANY_STORAGE_KEY)).toBe('c-real')
  })

  it('switches to a company the user just created', async () => {
    authApi.getMe.mockResolvedValue({ user: ME.user, memberships: [] })
    const session = useSessionStore()
    await session.load()

    session.addCompany({
      id: 'c-new',
      name: 'New Co',
      role: 'owner',
      is_sample: true,
      packs: ['inventory'],
      template_key: 'product_maker',
      template_version: 1,
      timezone: 'Asia/Kolkata',
      currency: 'INR',
      created_at: '2026-12-12T00:00:00Z',
    })

    expect(session.currentMembership).toEqual({
      company_id: 'c-new',
      company_name: 'New Co',
      role: 'owner',
      is_sample: true,
      packs: ['inventory'],
      archived: false,
    })
  })
  it('keeps archived companies apart, also the one that was on screen', async () => {
    localStorage.setItem(COMPANY_STORAGE_KEY, 'c-sample')
    const [sample, real] = ME.memberships
    authApi.getMe.mockResolvedValue({ ...ME, memberships: [{ ...sample, archived: true }, real] })
    const session = useSessionStore()

    await session.load()

    expect(session.currentCompanyId).toBe('c-real')
    expect(session.memberships).toEqual([real])
    expect(session.archived.map((m) => m.company_id)).toEqual(['c-sample'])
  })
})
