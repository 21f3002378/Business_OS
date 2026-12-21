import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import {
  deliveryAnswer,
  deliveryChanges,
  deliveryOk,
  deliverySent,
  getDelivery,
} from '@/api/clientWork.js'
import DeliveryPanel from '@/components/clients/DeliveryPanel.vue'

vi.mock('@/api/clientWork.js', () => ({
  getDelivery: vi.fn(),
  deliverNow: vi.fn(),
  deliverySent: vi.fn(),
  deliveryAnswer: vi.fn(),
  deliveryOk: vi.fn(),
  deliveryChanges: vi.fn(),
}))

let wrapper
beforeEach(() => vi.resetAllMocks())
afterEach(() => wrapper?.unmount())

const delivery = (more = {}) => ({
  id: 'd1',
  round: 1,
  label: 'First cut',
  text: 'Hello! Your work is ready.',
  plain: false,
  link: 'https://drive.example.com/out',
  state: 'drafted',
  sent_on: null,
  answered_on: null,
  client_words: '',
  sorted_as: null,
  nudge: '',
  waiting_days: 0,
  ...more,
})
const panel = (deliveries, more = {}) => ({
  quote_id: 'q',
  rounds_included: 2,
  can_deliver_now: false,
  deliveries,
  ...more,
})

async function show(data) {
  getDelivery.mockResolvedValue(data)
  wrapper = mount(DeliveryPanel, {
    props: { companyId: 'c', enquiryId: 'e', client: 'Asha', currency: 'INR' },
    global: { plugins: [PrimeVue] },
  })
  await flushPromises()
}
const button = (label) => wrapper.findAll('button').find((each) => each.text() === label)

describe('DeliveryPanel', () => {
  it('shows the message to copy and the link, and says "I sent it" once', async () => {
    await show(panel([delivery()]))
    expect(wrapper.text()).toContain('Hello! Your work is ready.')
    expect(wrapper.text()).toContain('https://drive.example.com/out')
    deliverySent.mockResolvedValue(panel([delivery({ state: 'sent', sent_on: '2026-12-21' })]))
    await button('I sent it').trigger('click')
    await flushPromises()
    expect(deliverySent).toHaveBeenCalledWith('c', 'd1')
    expect(wrapper.text()).toContain('Sent')
    expect(button('I sent it')).toBeUndefined()
  })

  it('pastes the answer of the client for the Delivery manager', async () => {
    await show(panel([delivery({ state: 'sent', sent_on: '2026-12-21' })]))
    await button("Paste the client's answer").trigger('click')
    await wrapper.find('textarea').setValue('Please change the music')
    deliveryAnswer.mockResolvedValue(
      panel([
        delivery({
          state: 'sent',
          client_words: 'Please change the music',
          sorted_as: 'changes',
        }),
      ]),
    )
    await button('Give it to the Delivery manager').trigger('click')
    await flushPromises()
    expect(deliveryAnswer).toHaveBeenCalledWith('c', 'd1', 'Please change the music')
    expect(wrapper.text()).toContain('wants changes')
  })

  it('says a complaint is for the owner to read', async () => {
    await show(
      panel([
        delivery({ state: 'sent', client_words: 'Not happy!', sorted_as: 'complaint' }),
      ]),
    )
    expect(wrapper.text()).toContain('Please read it yourself')
  })

  it('writes down yes only when the owner presses it', async () => {
    await show(panel([delivery({ state: 'sent', client_words: 'Great', sorted_as: 'ok' })]))
    expect(deliveryOk).not.toHaveBeenCalled()
    deliveryOk.mockResolvedValue(panel([delivery({ state: 'ok' })]))
    await button('The client said yes').trigger('click')
    await flushPromises()
    expect(deliveryOk).toHaveBeenCalledWith('c', 'd1')
    expect(wrapper.text()).toContain('The client said yes')
  })

  it('gives changes at once inside the rounds of the quote', async () => {
    await show(panel([delivery({ state: 'sent' })]))
    deliveryChanges.mockResolvedValue(panel([delivery({ state: 'changes' })]))
    await button('Give the changes to the editor').trigger('click')
    await flushPromises()
    expect(deliveryChanges).toHaveBeenCalledWith('c', 'd1')
  })

  it('asks free or paid before a round beyond the quote', async () => {
    await show(panel([delivery({ round: 2, state: 'sent' })]))
    await button('Give the changes to the editor').trigger('click')
    expect(deliveryChanges).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('more rounds than the quote has')
    deliveryChanges.mockResolvedValue(panel([delivery({ round: 2, state: 'changes' })]))
    await wrapper.find('input[inputmode="decimal"]').setValue('1500')
    await button('Add it to the last bill').trigger('click')
    await flushPromises()
    expect(deliveryChanges).toHaveBeenCalledWith('c', 'd1', { extra_minor: 150000 })
  })

  it('shows the reminder when nobody answered', async () => {
    await show(
      panel([
        delivery({
          state: 'no_answer',
          sent_on: '2026-12-17',
          waiting_days: 4,
          nudge: 'Did you get time to look?',
        }),
      ]),
    )
    expect(wrapper.text()).toContain('No answer for 4 days')
    expect(wrapper.text()).toContain('Did you get time to look?')
  })
})
