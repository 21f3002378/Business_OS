import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ApiError } from '@/api/client.js'
import { getOrgGraph } from '@/api/companies.js'
import { askToHire, getHiring } from '@/api/hiring.js'
import { useSessionStore } from '@/stores/session.js'
import EmployeesView from '@/views/EmployeesView.vue'

import { makeTask, ME, ORG_GRAPH } from '../helpers.js'

vi.mock('@/api/companies.js', () => ({ getOrgGraph: vi.fn() }))
vi.mock('@/api/hiring.js', () => ({ askToHire: vi.fn(), getHiring: vi.fn() }))

const HIRING = { can_hire: true, member_id: 'ceo', offers: ['Check the stock', 'Remind customers'] }

let wrapper
let router

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = ME.user
  session.memberships = ME.memberships
  getOrgGraph.mockResolvedValue(ORG_GRAPH)
  getHiring.mockResolvedValue(HIRING)
})

afterEach(() => wrapper?.unmount())

async function show() {
  router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/', component: EmployeesView }],
  })
  await router.push('/')
  wrapper = mount(EmployeesView, { global: { plugins: [PrimeVue, router] } })
  await flushPromises()
}

const text = () => wrapper.text().replace(/\s+/g, ' ')

async function ask(wish) {
  await wrapper.find('textarea').setValue(wish)
  await wrapper.find('form').trigger('submit')
  await flushPromises()
}

describe('hiring with a sentence', () => {
  it('asks the CEO, and opens what the CEO makes of it', async () => {
    askToHire.mockResolvedValue(makeTask({ id: 'h1', type: 'org.hire', status: 'ready' }))
    await show()
    expect(text()).toContain('Ask Aditi')
    expect(text()).toContain('Remind customers')

    await ask('  someone for reminders ')

    expect(askToHire).toHaveBeenCalledWith('c-sample', 'someone for reminders')
    expect(router.currentRoute.value.query).toEqual({ task: 'h1' })
    expect(wrapper.find('textarea').element.value).toBe('')
  })

  it('sends a double click once', async () => {
    askToHire.mockReturnValue(new Promise(() => {}))
    await show()
    await wrapper.find('textarea').setValue('someone for reminders')

    wrapper.find('form').trigger('submit')
    wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(askToHire).toHaveBeenCalledTimes(1)
  })

  it('keeps the words when something goes wrong, and needs some', async () => {
    askToHire.mockRejectedValue(new ApiError(0, 'network_error', 'Cannot be reached.'))
    await show()
    await ask(' ')
    expect(text()).toContain('Write in a few words whom you need.')
    expect(askToHire).not.toHaveBeenCalled()

    await ask('someone for reminders')
    expect(text()).toContain('Cannot be reached.')
    expect(wrapper.find('textarea').element.value).toBe('someone for reminders')
  })

  it('says why an older company cannot hire', async () => {
    getHiring.mockResolvedValue({ can_hire: false, member_id: null, offers: [] })
    await show()
    expect(text()).toContain('In a new company you can.')
    expect(wrapper.find('textarea').exists()).toBe(false)
  })

  it('is not there for staff', async () => {
    useSessionStore().selectCompany('c-real')
    await show()
    expect(getHiring).not.toHaveBeenCalled()
    expect(wrapper.find('textarea').exists()).toBe(false)
  })
})
