import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { getAgreement, setAgreement } from '@/api/agreement.js'
import AllowCard from '@/components/talk/AllowCard.vue'

vi.mock('@/api/agreement.js', () => ({ getAgreement: vi.fn(), setAgreement: vi.fn() }))

const TERMS = { version: 4, service: 'Claude', company: 'Anthropic', promises: ['No training'] }
const stubs = { RouterLink: { template: '<a><slot /></a>' } }
const card = async () => {
  const wrapper = mount(AllowCard, {
    props: { companyId: 'c1' },
    global: { plugins: [PrimeVue], stubs },
  })
  await flushPromises()
  return wrapper
}

describe('AllowCard', () => {
  beforeEach(() => vi.resetAllMocks())

  it('shows the promises and Allow while the owner has not agreed', async () => {
    getAgreement.mockResolvedValue({ needed: true, agreed: false, terms: TERMS })
    const wrapper = await card()
    expect(wrapper.text()).toContain('Aditi may not read your company yet')
    expect(wrapper.text()).toContain('No training')
  })

  it('sends the version that was shown, then goes away', async () => {
    getAgreement.mockResolvedValue({ needed: true, agreed: false, terms: TERMS })
    setAgreement.mockResolvedValue({ needed: true, agreed: true, terms: TERMS })
    const wrapper = await card()
    await wrapper.find('button').trigger('click')
    await flushPromises()
    expect(setAgreement).toHaveBeenCalledWith('c1', { agreed: true, version: 4 })
    expect(wrapper.emitted('allowed')).toHaveLength(1)
    expect(wrapper.find('section').exists()).toBe(false)
  })

  it('is not there for a sample, or after the yes', async () => {
    getAgreement.mockResolvedValue({ needed: false, agreed: false, terms: null })
    expect((await card()).find('section').exists()).toBe(false)
    getAgreement.mockResolvedValue({ needed: true, agreed: true, terms: TERMS })
    expect((await card()).find('section').exists()).toBe(false)
  })
})
