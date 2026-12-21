import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { addSupport, listCustomers, listSupport, markSupport } from '@/api/clientWork.js'
import SupportBox from '@/components/clients/SupportBox.vue'

vi.mock('@/api/clientWork.js', () => ({
  addSupport: vi.fn(),
  listCustomers: vi.fn(),
  listSupport: vi.fn(),
  markSupport: vi.fn(),
}))

let wrapper
beforeEach(() => vi.resetAllMocks())
afterEach(() => wrapper?.unmount())

const item = (more = {}) => ({
  id: 'i1',
  client: 'Asha',
  text: 'Where is my video?',
  written_on: '2026-12-21',
  sorted_as: 'question',
  for_the_owner: false,
  answer: null,
  not_known: false,
  state: 'open',
  ...more,
})

async function show(items) {
  listCustomers.mockResolvedValue({ contacts: [{ id: 'k', name: 'Asha' }] })
  listSupport.mockResolvedValue({ items })
  wrapper = mount(SupportBox, {
    props: { companyId: 'c' },
    global: { plugins: [PrimeVue] },
  })
  await flushPromises()
}

describe('SupportBox', () => {
  it('shows an answer to copy, with "I sent it"', async () => {
    await show([item({ answer: 'Job 12 is going on.', state: 'answered' })])
    expect(wrapper.text()).toContain('Job 12 is going on.')
    markSupport.mockResolvedValue({ items: [item({ answer: 'x', state: 'sent' })] })
    await wrapper
      .findAll('button')
      .find((each) => each.text() === 'I sent it')
      .trigger('click')
    expect(markSupport).toHaveBeenCalledWith('c', 'i1', 'sent')
  })

  it('says that a refund wish is for the owner and that no answer was written', async () => {
    await show([item({ sorted_as: 'refund', for_the_owner: true, text: 'Money back' })])
    expect(wrapper.text()).toContain('A refund wish')
    expect(wrapper.text()).toContain('Please read this yourself')
    expect(wrapper.text()).not.toContain('An answer that you can send')
  })

  it('says when the records do not answer', async () => {
    await show([item({ for_the_owner: true, not_known: true, state: 'answered' })])
    expect(wrapper.text()).toContain('The records do not answer this')
  })

  it('gives the pasted message to code and says who got it', async () => {
    await show([])
    await wrapper
      .findAll('button')
      .find((each) => each.text() === 'Paste a message from a client')
      .trigger('click')
    expect(addSupport).not.toHaveBeenCalled()
    wrapper.vm.client = 'k'
    await wrapper.find('textarea').setValue('Looks good')
    addSupport.mockResolvedValue({ to: 'delivery', id: 'd' })
    listSupport.mockResolvedValue({ items: [] })
    await wrapper.vm.$nextTick()
    await wrapper
      .findAll('button')
      .find((each) => each.text() === 'Give it to the right person')
      .trigger('click')
    await flushPromises()
    expect(addSupport).toHaveBeenCalledWith('c', 'k', 'Looks good')
    expect(wrapper.text()).toContain('answer to the finished work')
  })
})
