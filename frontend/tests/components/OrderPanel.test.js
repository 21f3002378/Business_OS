import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { addClientAnswer, changeOrderDetail, questionsSent } from '@/api/clientWork.js'
import OrderPanel from '@/components/clients/OrderPanel.vue'
import { lookAgainIn, stageOf } from '@/lib/clientWork.js'

vi.mock('@/api/clientWork.js', () => ({
  addClientAnswer: vi.fn(),
  changeOrderDetail: vi.fn(),
  questionsSent: vi.fn(),
}))

let wrapper
beforeEach(() => vi.resetAllMocks())
afterEach(() => wrapper?.unmount())

const order = (more = {}) => ({
  state: 'waiting_for_client',
  form_key: 'order',
  form_version: 1,
  details: [{ key: 'what', label: 'What', words: 'promo reel', value: 'promo', by: 'ai' }],
  missing: [{ key: 'deadline', label: 'Deadline' }],
  questions: [{ key: 'deadline', text: 'When do you need it?' }],
  questions_text: 'Hello! When do you need it?',
  questions_sent: false,
  for_the_owner: '',
  reason: null,
  language: 'en',
  ...more,
})

const show = (o = order(), messages = []) => {
  wrapper = mount(OrderPanel, {
    props: { companyId: 'c', enquiryId: 'e', client: 'Asha', order: o, messages },
    global: { plugins: [PrimeVue] },
  })
}
const button = (label) => wrapper.findAll('button').find((each) => each.text() === label)

describe('OrderPanel', () => {
  it('shows the details, what is missing and the text to copy', () => {
    show()
    expect(wrapper.text()).toContain('promo reel')
    expect(wrapper.text()).toContain('Still missing: Deadline')
    expect(wrapper.text()).toContain('Hello! When do you need it?')
  })

  it('says that the questions were sent, once', async () => {
    questionsSent.mockResolvedValue({})
    show()
    await button('I sent them').trigger('click')
    await flushPromises()
    expect(questionsSent).toHaveBeenCalledWith('c', 'e')
    expect(wrapper.emitted('changed')).toHaveLength(1)
  })

  it('does not offer "I sent them" again', () => {
    show(order({ questions_sent: true }))
    expect(button('I sent them')).toBeUndefined()
    expect(wrapper.text()).toContain('Paste the answer')
  })

  it('gives a pasted answer to the Receptionist', async () => {
    addClientAnswer.mockResolvedValue({})
    show()
    await button("Paste the client's answer").trigger('click')
    await wrapper.get('textarea').setValue('  By Friday  ')
    await button('Give it to the Receptionist').trigger('click')
    await flushPromises()
    expect(addClientAnswer).toHaveBeenCalledWith('c', 'e', 'By Friday')
  })

  it('changes a detail by hand', async () => {
    changeOrderDetail.mockResolvedValue({})
    show()
    await button('Change').trigger('click')
    await wrapper.get('input').setValue('two promo reels')
    await button('Save').trigger('click')
    await flushPromises()
    expect(changeOrderDetail).toHaveBeenCalledWith('c', 'e', 'what', 'two promo reels')
  })

  it('shows what the client asked the owner, and the reason when it needs the owner', () => {
    show(order({ state: 'needs_owner', reason: 'Add your prices first.', for_the_owner: 'Cheaper?' }))
    expect(wrapper.text()).toContain('Add your prices first.')
    expect(wrapper.text()).toContain('What the client asked you:')
    expect(wrapper.text()).toContain('Cheaper?')
  })

  it('says that it is being read', () => {
    show(order({ state: 'reading', details: [], missing: [], questions_text: '' }))
    expect(wrapper.text()).toContain('is reading the text')
  })
})

describe('the states of an order', () => {
  it('has words for the three new states, and looks again while it is read', () => {
    expect(stageOf({ stage: 'reading' }).label).toBe('Being read')
    expect(stageOf({ stage: 'waiting_for_client' }).label).toBe('Waiting for the client')
    expect(stageOf({ stage: 'needs_owner' }).label).toBe('For you to look at')
    expect(lookAgainIn([{ stage: 'reading' }])).toBe(3000)
  })
})
