import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { getAgreement, setAgreement } from '@/api/agreement.js'
import { ApiError } from '@/api/client.js'
import AiAgreement from '@/components/control/AiAgreement.vue'

vi.mock('@/api/agreement.js', () => ({ getAgreement: vi.fn(), setAgreement: vi.fn() }))

const state = (more = {}) => ({
  needed: true,
  agreed: false,
  agreed_at: null,
  terms: {
    version: 2,
    service: 'Claude',
    company: 'Anthropic',
    promises: ['Anthropic deletes it within 30 days.'],
    links: [{ label: 'Terms', url: 'https://example.com/terms' }],
  },
  ...more,
})

beforeEach(() => vi.resetAllMocks())

async function show(answer) {
  getAgreement.mockResolvedValue(answer)
  const wrapper = mount(AiAgreement, {
    props: { companyId: 'c-real' },
    global: { plugins: [PrimeVue] },
  })
  await flushPromises()
  return wrapper
}
const button = (wrapper, label) => wrapper.findAll('button').find((b) => b.text() === label)

describe('the agreement', () => {
  it('is off at the start, and says what is sent and to whom', async () => {
    const wrapper = await show(state())
    for (const part of [
      'Claude, the AI of Anthropic',
      'What is sent',
      'What is taken out first',
      'Anthropic deletes it within 30 days.',
    ]) {
      expect(wrapper.text()).toContain(part)
    }
    expect(wrapper.find('a').attributes('href')).toBe('https://example.com/terms')

    // "No" is as easy as "Yes": the same kind of button, side by side
    const [yes, no] = ['Yes, allow it', 'No'].map((label) => button(wrapper, label))
    expect(no.classes()).toEqual(yes.classes())
    await no.trigger('click')
    expect(setAgreement).not.toHaveBeenCalled()
    expect(button(wrapper, 'Read about it again')).toBeTruthy()
  })

  it('is given for the text that was read, and taken back', async () => {
    const wrapper = await show(state())
    setAgreement.mockResolvedValueOnce(state({ agreed: true, agreed_at: '2026-12-14T05:00:00Z' }))
    await button(wrapper, 'Yes, allow it').trigger('click')
    await flushPromises()
    expect(setAgreement).toHaveBeenCalledWith('c-real', { agreed: true, version: 2 })
    expect(wrapper.text()).toContain('You allowed Claude')

    setAgreement.mockResolvedValueOnce(state())
    await button(wrapper, 'Stop it').trigger('click')
    await flushPromises()
    expect(setAgreement).toHaveBeenLastCalledWith('c-real', { agreed: false, version: 2 })
    expect(wrapper.text()).not.toContain('You allowed Claude')
  })

  it('shows the new text when it changed in the meantime', async () => {
    const wrapper = await show(state())
    setAgreement.mockRejectedValue(new ApiError(409, 'text_changed', 'Please read it again.'))
    await button(wrapper, 'Yes, allow it').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('Please read it again.')
    expect(getAgreement).toHaveBeenCalledTimes(2)
  })

  it('is not there when no service asks for it', async () => {
    const wrapper = await show(state({ needed: false, terms: null }))
    expect(wrapper.text()).toBe('')
  })
})
