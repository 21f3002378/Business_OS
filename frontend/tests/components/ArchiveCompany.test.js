import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { getMe } from '@/api/auth.js'
import { ApiError } from '@/api/client.js'
import { archiveCompany, restoreCompany } from '@/api/companies.js'
import ArchiveCompany from '@/components/control/ArchiveCompany.vue'
import ArchivedCompanies from '@/components/builder/ArchivedCompanies.vue'
import { useSessionStore } from '@/stores/session.js'

import { ME } from '../helpers.js'

const push = vi.hoisted(() => vi.fn())
vi.mock('vue-router', () => ({ useRouter: () => ({ push }) }))
vi.mock('@/api/auth.js', () => ({ getMe: vi.fn() }))
vi.mock('@/api/companies.js', () => ({ archiveCompany: vi.fn(), restoreCompany: vi.fn() }))

const [SAMPLE, REAL] = ME.memberships
const PUT_AWAY = { ...ME, memberships: [{ ...SAMPLE, archived: true }, REAL] }

let wrapper
let session

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
  setActivePinia(createPinia())
  session = useSessionStore()
})
afterEach(() => wrapper?.unmount())

const show = (component, props) => {
  wrapper = mount(component, { props, global: { plugins: [PrimeVue] } })
}
const button = (label) => wrapper.findAll('button').find((b) => b.text() === label)
const text = () => wrapper.text().replace(/\s+/g, ' ')

describe('putting a company away', () => {
  beforeEach(async () => {
    getMe.mockResolvedValue(ME)
    await session.load()
    show(ArchiveCompany, { companyId: 'c-sample', name: SAMPLE.company_name })
    await button('Archive this company').trigger('click')
  })

  it('asks once more and says that nothing is deleted', async () => {
    expect(text()).toContain(`Archive ${SAMPLE.company_name}?`)
    expect(text()).toContain('Nothing is deleted')
    expect(archiveCompany).not.toHaveBeenCalled()

    await button('Back').trigger('click')

    expect(button('Archive this company')).toBeTruthy()
  })

  it('shows another company afterwards, and sends a double click once', async () => {
    getMe.mockResolvedValue(PUT_AWAY)

    button('Yes, archive it').trigger('click')
    button('Yes, archive it').trigger('click')
    await flushPromises()

    expect(archiveCompany).toHaveBeenCalledExactlyOnceWith('c-sample')
    expect(session.currentCompanyId).toBe('c-real')
    expect(push).toHaveBeenCalledWith({ name: 'home' })
  })

  it('stays when it did not work', async () => {
    archiveCompany.mockRejectedValue(new ApiError(500, 'internal', 'Something went wrong.'))

    await button('Yes, archive it').trigger('click')
    await flushPromises()

    expect(text()).toContain('Something went wrong.')
    expect(push).not.toHaveBeenCalled()
  })
})

describe('the archived companies', () => {
  it('shows nothing when there are none', async () => {
    getMe.mockResolvedValue(ME)
    await session.load()
    show(ArchivedCompanies)

    expect(wrapper.text()).toBe('')
  })

  it('brings one back and opens it', async () => {
    getMe.mockResolvedValue(PUT_AWAY)
    await session.load()
    show(ArchivedCompanies)
    expect(text()).toContain(SAMPLE.company_name)

    getMe.mockResolvedValue(ME)
    await button('Bring back').trigger('click')
    await flushPromises()

    expect(restoreCompany).toHaveBeenCalledExactlyOnceWith('c-sample')
    expect(session.currentCompanyId).toBe('c-sample')
    expect(push).toHaveBeenCalledWith({ name: 'home' })
  })

  it('gives staff no button', async () => {
    getMe.mockResolvedValue({ ...ME, memberships: [SAMPLE, { ...REAL, archived: true }] })
    await session.load()
    show(ArchivedCompanies)

    expect(text()).toContain(REAL.company_name)
    expect(wrapper.find('button').exists()).toBe(false)
  })
})
