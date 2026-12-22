import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { getModelLevel, setModelLevel } from '@/api/members.js'
import ModelLevel from '@/components/office/ModelLevel.vue'

vi.mock('@/api/members.js', () => ({ getModelLevel: vi.fn(), setModelLevel: vi.fn() }))

const OPTIONS = [
  { level: 'light', label: 'Light', credits: 2 },
  { level: 'strong', label: 'Strong', credits: 6 },
]

beforeEach(() => vi.resetAllMocks())

const show = async () => {
  const wrapper = mount(ModelLevel, {
    props: { companyId: 'c1', memberId: 'm1' },
    global: { plugins: [PrimeVue] },
  })
  await flushPromises()
  return wrapper
}

describe('how strong is the AI', () => {
  it('shows nothing when the AI service has no choice', async () => {
    getModelLevel.mockResolvedValue({ level: null, options: [] })
    expect((await show()).text()).toBe('')
  })

  it('shows the price of each level and sends the choice', async () => {
    getModelLevel.mockResolvedValue({ level: null, options: OPTIONS })
    setModelLevel.mockResolvedValue({ level: 'strong', options: OPTIONS })
    const wrapper = await show()
    expect(wrapper.text()).toContain('Strong: 6 credits for a report')

    await wrapper.findAll('button')[1].trigger('click')
    await flushPromises()

    expect(setModelLevel).toHaveBeenCalledWith('c1', 'm1', 'strong')
    expect(wrapper.findAll('button')[1].attributes('aria-pressed')).toBe('true')
  })
})
