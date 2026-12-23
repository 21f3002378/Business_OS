import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { startDraft } from '@/api/builder.js'
import { ApiError } from '@/api/client.js'
import AddCompany from '@/components/builder/AddCompany.vue'
import { useSessionStore } from '@/stores/session.js'

import { makePlan } from '../plans.js'

vi.mock('@/api/builder.js', () => ({
  startDraft: vi.fn(),
  throwAway: vi.fn(),
  getPlan: vi.fn(),
  getFirstQuestion: vi.fn().mockResolvedValue(null),
}))
vi.mock('@/api/companies.js', () => ({
  listTemplates: vi.fn(async () => []),
  createCompany: vi.fn(),
  restoreCompany: vi.fn(),
}))

const TEXT = 'We make clay pots and teach pottery to children.'
let router

beforeEach(() => {
  vi.resetAllMocks()
  sessionStorage.clear()
  setActivePinia(createPinia())
})

async function mountIt() {
  const page = { template: '<p>page</p>' }
  router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'new-company', component: page },
      { path: '/new-company/:companyId', name: 'plan', component: page },
    ],
  })
  await router.push('/')
  const wrapper = mount(AddCompany, { global: { plugins: [PrimeVue, router] } })
  await flushPromises()
  return wrapper
}

describe('adding a company', () => {
  it('sends the description once and shows how far it is', async () => {
    startDraft.mockResolvedValue(makePlan())
    const wrapper = await mountIt()

    await wrapper.get('textarea').setValue(TEXT)
    await wrapper.get('form').trigger('submit')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(startDraft).toHaveBeenCalledTimes(1)
    expect(startDraft).toHaveBeenCalledWith({
      text: TEXT,
      isSample: true,
      byHand: false,
      aiReads: null,
      termsVersion: null,
    })
    expect(router.currentRoute.value.params.companyId).toBe('c-draft')
    expect(useSessionStore().drafts).toHaveLength(1)
  })

  it('never lets an AI read about a real company', async () => {
    startDraft.mockResolvedValue(makePlan())
    const wrapper = await mountIt()

    await wrapper.get('textarea').setValue(TEXT)
    await wrapper.get('input[type=checkbox]').setValue(false)
    expect(wrapper.text()).toContain('the AI reads what you write only if you say yes')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(startDraft).toHaveBeenCalledWith({
      text: TEXT,
      isSample: false,
      byHand: true,
      aiReads: null,
      termsVersion: null,
    })
  })

  it('asks for more than a word, and loses nothing when it cannot be sent', async () => {
    const wrapper = await mountIt()
    await wrapper.get('textarea').setValue('Pots')
    await wrapper.get('form').trigger('submit')
    expect(wrapper.text()).toContain('Please write two or three sentences')
    expect(startDraft).not.toHaveBeenCalled()

    startDraft.mockRejectedValue(new ApiError(0, 'network_error', 'BusinessOS cannot be reached.'))
    await wrapper.get('textarea').setValue(TEXT)
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(wrapper.text()).toContain('BusinessOS cannot be reached.')

    const again = await mountIt()
    expect(again.get('textarea').element.value).toBe(TEXT)
  })

  it('offers to go on with what is not finished', async () => {
    useSessionStore().addDraft(makePlan())
    const wrapper = await mountIt()

    expect(wrapper.text()).toContain('Not finished yet')
    await wrapper.get('li a').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.params.companyId).toBe('c-draft')
  })
})
