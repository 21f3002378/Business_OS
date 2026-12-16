import { mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { describe, expect, it, vi } from 'vitest'

import DescribeForm from '@/components/builder/DescribeForm.vue'

vi.mock('@/api/speech.js', () => ({}))
vi.mock('@/components/SpeakButton.vue', () => ({
  default: { name: 'SpeakButton', template: '<span />' },
}))

const form = () => mount(DescribeForm, { global: { plugins: [PrimeVue] } })
const tickBoxes = (wrapper) =>
  wrapper.findAll('button').find((b) => b.text() === 'I would rather tick boxes')

describe('DescribeForm', () => {
  it('tick boxes without a text', async () => {
    const wrapper = form()
    await tickBoxes(wrapper).trigger('click')
    expect(wrapper.emitted('send')).toEqual([[{ text: '', isSample: true, byHand: true }]])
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
})
