import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { describe, expect, it, vi } from 'vitest'

import { getFirstQuestion } from '@/api/builder.js'
import DescribeForm from '@/components/builder/DescribeForm.vue'

const TERMS = { version: 3, service: 'Claude', company: 'Anthropic', promises: ['A'], links: [] }
vi.mock('@/api/builder.js', () => ({ getFirstQuestion: vi.fn().mockResolvedValue(null) }))
vi.mock('@/api/speech.js', () => ({}))
vi.mock('@/components/common/SpeakButton.vue', () => ({
  default: { name: 'SpeakButton', template: '<span />' },
}))

const form = () => mount(DescribeForm, { global: { plugins: [PrimeVue] } })
const tickBoxes = (wrapper) =>
  wrapper.findAll('button').find((b) => b.text() === 'I would rather tick boxes')

describe('DescribeForm', () => {
  it('tick boxes without a text', async () => {
    const wrapper = form()
    await tickBoxes(wrapper).trigger('click')
    expect(wrapper.emitted('send')).toEqual([[{ text: '', isSample: true, byHand: true, aiReads: null, termsVersion: null }]])
    expect(wrapper.text()).not.toContain('Please write two or three sentences')
  })

  it('puts an example into the box and sends nothing', async () => {
    const wrapper = form()
    await wrapper
      .findAll('button')
      .find((b) => b.text() === 'A pickle maker')
      .trigger('click')
    expect(wrapper.find('textarea').element.value).toContain('We make pickles at home')
    expect(wrapper.emitted('send')).toBeUndefined()
  })

  it('still wants two sentences for the other button', async () => {
    const wrapper = form()
    await wrapper.find('form').trigger('submit')
    expect(wrapper.emitted('send')).toBeUndefined()
    expect(wrapper.text()).toContain('Please write two or three sentences')
  })

  it('clears the message when boxes are chosen afterwards', async () => {
    const wrapper = form()
    await wrapper.find('form').trigger('submit')
    await tickBoxes(wrapper).trigger('click')
    expect(wrapper.text()).not.toContain('Please write two or three sentences')
  })

  describe('the first question of a real company', () => {
    const TEXT = 'We edit videos for clients and send them the files.'
    const real = async () => {
      getFirstQuestion.mockResolvedValue(TERMS)
      const wrapper = mount(DescribeForm, {
        props: { text: TEXT, sample: false },
        global: { plugins: [PrimeVue] },
      })
      await flushPromises()
      return wrapper
    }
    const press = (wrapper, label) =>
      wrapper
        .findAll('button')
        .find((b) => b.text() === label)
        .trigger('click')

    it('is asked before anything is sent', async () => {
      const wrapper = await real()
      expect(wrapper.text()).toContain('May the AI read this company?')
      await wrapper.find('form').trigger('submit')
      expect(wrapper.emitted('send')).toBeUndefined()
      expect(wrapper.text()).toContain('Please answer this question first.')
    })

    it('a yes sends the text and the version that was read', async () => {
      const wrapper = await real()
      await press(wrapper, 'Yes, allow it')
      await wrapper.find('form').trigger('submit')
      expect(wrapper.emitted('send')).toEqual([
        [{ text: TEXT, isSample: false, byHand: false, aiReads: true, termsVersion: 3 }],
      ])
    })

    it('a no goes by hand, even without a text', async () => {
      const wrapper = await real()
      await wrapper.find('textarea').setValue('')
      await press(wrapper, 'No, not now')
      await wrapper.find('form').trigger('submit')
      expect(wrapper.emitted('send')[0][0]).toMatchObject({ byHand: true, aiReads: false })
    })

    it('is not asked for a sample company', async () => {
      getFirstQuestion.mockResolvedValue(TERMS)
      const wrapper = mount(DescribeForm, { global: { plugins: [PrimeVue] } })
      await flushPromises()
      expect(wrapper.text()).not.toContain('May the AI read this company?')
    })
  })
})
