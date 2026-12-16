import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import InputNumber from 'primevue/inputnumber'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ApiError } from '@/api/client.js'
import * as api from '@/api/clientWork.js'
import { usePriceListStore } from '@/stores/clientWork.js'
import { useSessionStore } from '@/stores/session.js'
import ClientsView from '@/views/ClientsView.vue'

import { ME, QUOTE_LINES } from '../helpers.js'

vi.mock('@/api/clientWork.js', () => ({
  getPriceList: vi.fn(),
  addPriceItem: vi.fn(),
  changePriceItem: vi.fn(),
  listEnquiries: vi.fn(),
  addEnquiry: vi.fn(),
  prepareQuote: vi.fn(),
  answerQuote: vi.fn(),
  markPartDone: vi.fn(),
  prepareInvoice: vi.fn(),
}))
vi.mock('@/api/ledger.js', () => ({ moneyCameIn: vi.fn() }))

const item = (id, name, price, more = {}) => ({
  id,
  name,
  unit: 'each',
  price_minor: price,
  status: 'active',
  ...more,
})
const PRICES = [item('logo', 'Logo', 1200000), item('old', 'Flyer', 50000, { status: 'archived' })]

const part = (key, more = {}) => ({
  id: key,
  key,
  amount_minor: 3833300,
  done_on: null,
  is_next: false,
  invoice_number: null,
  invoiced_on: null,
  invoice_text: null,
  invoice_asked: false,
  bill_id: null,
  open_minor: null,
  ...more,
})
const quote = (more = {}) => ({
  id: 'q1',
  number: 3,
  status: 'sent',
  quoted_on: '2026-12-14',
  valid_until: '2026-12-29',
  too_old: false,
  answered_on: null,
  discount_percent: 0,
  total_minor: 11500000,
  letter: 'Hello Green Leaf Cafe',
  lines: QUOTE_LINES,
  parts: [part('start'), part('middle'), part('end')],
  ...more,
})
const enquiry = (stage, more = {}) => ({
  id: 'e1',
  contact_id: 'c1',
  client: 'Green Leaf Cafe',
  text: 'We need a logo.',
  received_on: '2026-12-14',
  stage,
  task_id: null,
  stuck: null,
  quote: null,
  ...more,
})

let wrapper
let router

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = ME.user
  session.memberships = [{ ...ME.memberships[0], packs: ['client_work'] }]
})

afterEach(() => wrapper?.unmount())

async function show(enquiries = [], { prices = PRICES, ai = true } = {}) {
  api.getPriceList.mockResolvedValue({ currency: 'INR', items: prices })
  api.listEnquiries.mockResolvedValue({
    currency: 'INR',
    ai_reads: ai,
    enquiries,
    next_cursor: null,
  })
  const page = { template: '<div />' }
  router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/clients', component: ClientsView },
      { path: '/today', name: 'today', component: page },
      { path: '/control/this-company', name: 'this-company', component: page },
      { path: '/control/team', name: 'team', component: page },
    ],
  })
  await router.push('/clients')
  wrapper = mount(ClientsView, {
    attachTo: document.body,
    global: { plugins: [PrimeVue, router] },
  })
  await flushPromises()
}

const text = () => wrapper.text().replace(/\s+/g, ' ')
const button = (label) => wrapper.findAll('button').find((b) => b.text() === label)
async function click(label) {
  await button(label).trigger('click')
  await flushPromises()
}

describe('an empty page', () => {
  it('asks for the price list first', async () => {
    await show([], { prices: [] })
    expect(text()).toContain('First write down what you sell')

    await click('Write my price list')
    const [name, unit] = wrapper.findAll('form input')
    await name.setValue(' Logo ')
    expect(unit.element.value).toBe('each')
    await wrapper.find('form').trigger('submit')
    expect(text()).toContain('Write what it is, what you count, and the price.')
    wrapper.findComponent(InputNumber).vm.$emit('update:modelValue', 12000.5)
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(api.addPriceItem).toHaveBeenCalledWith('c-sample', {
      name: 'Logo',
      unit: 'each',
      price_minor: 1200050,
    })
    expect(api.getPriceList).toHaveBeenCalledTimes(2)
  })

  it('says what to do when there is no enquiry', async () => {
    await show()
    expect(text()).toContain('There is no enquiry yet')
  })
})

describe('the price list', () => {
  it('can be changed, and lines go away and come back', async () => {
    await show()
    expect(text()).toContain('₹12,000')
    expect(text()).not.toContain('Flyer')

    await click('Change')
    await click('Take it out')
    expect(api.changePriceItem).toHaveBeenLastCalledWith('c-sample', 'logo', {
      status: 'archived',
    })

    await click('Taken out (1)')
    await click('Bring back')
    expect(api.changePriceItem).toHaveBeenLastCalledWith('c-sample', 'old', { status: 'active' })
  })

  it('shows what the server does not take', async () => {
    await show()
    api.changePriceItem.mockRejectedValue(new ApiError(409, 'name_taken', 'Logo is there already.'))
    await click('Change')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(text()).toContain('Logo is there already.')
    expect(wrapper.find('form').exists()).toBe(true)
  })
})

describe('a new enquiry', () => {
  it('is saved once, also after two clicks', async () => {
    await show()
    await click('New enquiry')
    await wrapper.find('form').trigger('submit')
    expect(api.addEnquiry).not.toHaveBeenCalled()

    await wrapper.find('form input').setValue('Green Leaf Cafe')
    await wrapper.find('textarea').setValue('We need a logo.')
    api.addEnquiry.mockResolvedValue(enquiry('new'))
    wrapper.find('form').trigger('submit')
    wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(api.addEnquiry).toHaveBeenCalledTimes(1)
    expect(api.addEnquiry).toHaveBeenCalledWith(
      'c-sample',
      expect.objectContaining({
        text: 'We need a logo.',
        request_id: expect.stringMatching(/^[0-9a-f-]{36}$/),
      }),
    )
    expect(wrapper.find('form').exists()).toBe(false)
    expect(api.listEnquiries).toHaveBeenCalledTimes(2)
  })
})

describe('from the enquiry to the quote', () => {
  it('lets the employees prepare it', async () => {
    await show([enquiry('new')])
    await click('Prepare a quote')
    expect(api.prepareQuote).toHaveBeenCalledWith('c-sample', 'e1', null, 'parts')
  })

  it('lets the owner choose the lines where the AI may not read', async () => {
    await show([enquiry('new')], { ai: false })
    expect(button('Prepare a quote')).toBeUndefined()

    await click('Choose the lines myself')
    await wrapper.find('form').trigger('submit')
    expect(api.prepareQuote).not.toHaveBeenCalled()
    expect(text()).toContain('Tick at least one line.')
    await wrapper.find('input[type=checkbox]').setValue(true)
    expect(text()).not.toContain('Tick at least one line.')
    wrapper.findComponent(InputNumber).vm.$emit('update:modelValue', 2.5)
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(api.prepareQuote).toHaveBeenCalledWith('c-sample', 'e1', [
      { item_id: 'logo', quantity: '2.5' },
    ], 'parts')
  })

  it('offers a line that the owner adds to the price list meanwhile', async () => {
    await show([enquiry('new')])
    await click('Choose the lines myself')
    const page = item('page', 'Website page', 700000, { unit: 'page' })
    api.getPriceList.mockResolvedValue({ currency: 'INR', items: [...PRICES, page] })
    await usePriceListStore().load('c-sample')
    await flushPromises()
    expect(wrapper.find('.choose').text()).toContain('₹12,000 each')
    expect(wrapper.find('.choose').text()).toContain('₹7,000 per page')
  })

  it('says why nobody can go on, and what the owner can do', async () => {
    await show([
      enquiry('needs_help', { task_id: 't1', stuck: { task_id: 't2', reason: 'No such line.' } }),
    ])
    expect(text()).toContain('No such line.')
    expect(button('Try again')).toBeTruthy()
    expect(button('Choose the lines myself')).toBeTruthy()
  })

  it('links to the Team page when a post is missing', async () => {
    api.prepareQuote.mockRejectedValue(
      new ApiError(409, 'post_missing', 'Nobody does “Quote” yet: there is no Sales Manager.'),
    )
    await show([enquiry('new')])
    await click('Prepare a quote')

    expect(text()).toContain('there is no Sales Manager')
    const link = wrapper.find('a[href="/control/team"]')
    expect(link.exists()).toBe(true)
  })

  it('opens the quote that waits for a yes', async () => {
    await show([enquiry('to_approve', { task_id: 't1' })])
    await click('Look at the quote')
    expect(router.currentRoute.value.query.task).toBe('t1')
  })
})

describe('the answer of the client', () => {
  it('is yes or no, and the letter can be copied', async () => {
    await show([enquiry('quoted', { quote: quote() })])
    expect(text()).toContain('Quote 3')
    expect(text()).toContain('₹1,15,000')
    await click('Show the quote')
    expect(text()).toContain('Hello Green Leaf Cafe')
    expect(button('Copy')).toBeTruthy()

    await click('The client said yes')
    expect(api.answerQuote).toHaveBeenLastCalledWith('c-sample', 'q1', {
      answer: 'accepted',
      even_if_late: false,
    })
    await click('The client said no')
    expect(api.answerQuote).toHaveBeenLastCalledWith('c-sample', 'q1', {
      answer: 'declined',
      even_if_late: false,
    })
  })

  it('needs a clear decision when the quote is too old', async () => {
    await show([enquiry('quoted', { quote: quote({ too_old: true }) })])
    expect(text()).toContain('29 Dec 2026')
    expect(button('The client said yes')).toBeUndefined()
    await click('The client said yes, and I accept it')
    expect(api.answerQuote).toHaveBeenCalledWith('c-sample', 'q1', {
      answer: 'accepted',
      even_if_late: true,
    })
  })
})

describe('the job', () => {
  const job = quote({
    status: 'accepted',
    parts: [
      part('start', {
        done_on: '2026-12-14',
        invoice_number: 1,
        invoiced_on: '2026-12-14',
        invoice_text: 'Invoice 1',
        bill_id: 'b1',
        open_minor: 1000000,
      }),
      part('middle', { done_on: '2026-12-20' }),
      part('end', { is_next: true }),
    ],
  })

  it('shows each part with its invoice and the next step', async () => {
    await show([enquiry('job', { quote: job })])
    const parts = wrapper.findAll('.parts li').map((row) => row.text().replace(/\s+/g, ' '))

    expect(parts[0]).toContain('Invoice 1 of 14 Dec 2026')
    expect(parts[0]).toContain('₹10,000')
    expect(parts[0]).toContain('Money came in')
    expect(parts[2]).toContain('The work is finished')
    expect(parts[0] + parts[1]).not.toContain('The work is finished')

    await click('The work is finished')
    expect(api.markPartDone).toHaveBeenCalledWith('c-sample', 'end')
    await click('Prepare the invoice')
    expect(api.prepareInvoice).toHaveBeenCalledWith('c-sample', 'middle')
    await click('Show the invoice')
    expect(wrapper.find('.parts blockquote').text()).toBe('Invoice 1')
  })

  it('says it when something went wrong, and looks again', async () => {
    await show([enquiry('job', { quote: job })])
    api.markPartDone.mockRejectedValue(new ApiError(409, 'not_yet', 'Another part comes first.'))
    await click('The work is finished')
    expect(text()).toContain('Another part comes first.')
    expect(api.listEnquiries).toHaveBeenCalledTimes(2)
  })
})
