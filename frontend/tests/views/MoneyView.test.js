import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import InputNumber from 'primevue/inputnumber'
import Select from 'primevue/select'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '@/api/client.js'
import { getLedgerSummary, listLedgerEntries, listOpenBills, moneyCameIn } from '@/api/ledger.js'
import { useSessionStore } from '@/stores/session.js'
import MoneyView from '@/views/MoneyView.vue'

import { ME } from '../helpers.js'

vi.mock('@/api/ledger.js', () => ({
  getLedgerSummary: vi.fn(),
  listLedgerEntries: vi.fn(),
  listOpenBills: vi.fn(),
  moneyCameIn: vi.fn(),
}))

const SUMMARY = {
  currency: 'INR',
  cash_minor: 5000000,
  held_minor: 2097000,
  yours_minor: 2903000,
  owed_to_you_minor: 419400,
  promised_minor: 880000,
  customers: [{ contact_id: 'j', name: 'Joseph Fernandes', owed_to_you_minor: 419400 }],
}

const entry = (id, kind, amount, more = {}) => ({
  id,
  entry_date: '2026-12-12',
  kind,
  category: 'sales',
  amount_minor: amount,
  description: `Entry ${id}`,
  contact_name: null,
  reference: null,
  status: 'posted',
  ...more,
})

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = ME.user
  session.memberships = ME.memberships
  listOpenBills.mockResolvedValue({ currency: 'INR', bills: [] })
})

async function mountView() {
  const wrapper = mount(MoneyView, {
    global: { plugins: [PrimeVue], stubs: { RouterLink: RouterLinkStub } },
  })
  await flushPromises()
  return wrapper
}

describe('Money page', () => {
  it('shows the totals, who owes money, and signs only what moved cash', async () => {
    getLedgerSummary.mockResolvedValue(SUMMARY)
    listLedgerEntries.mockResolvedValue({
      items: [
        entry('1', 'income', 69900),
        entry('2', 'expense', 1800000),
        entry('3', 'receivable', 419400, { contact_name: 'Asha' }),
        entry('4', 'commitment', 880000, { status: 'cancelled' }),
      ],
      nextCursor: null,
    })

    const wrapper = await mountView()

    expect(getLedgerSummary).toHaveBeenCalledWith('c-sample')
    expect(wrapper.text()).toContain('· Asha')
    expect(wrapper.findAll('.stat-value').map((value) => value.text())).toEqual([
      '₹50,000',
      '₹20,970',
      '₹4,194',
      '₹8,800',
    ])
    expect(wrapper.text()).toContain('₹29,030 of it is yours')
    expect(wrapper.find('.owed').text()).toBe('Joseph Fernandes₹4,194')
    expect(wrapper.findAll('td .amount').map((amount) => amount.text())).toEqual([
      '+₹699',
      '−₹18,000',
      '₹4,194',
      '₹8,800',
    ])
    expect(wrapper.text()).toContain('Promised to supplier · Cancelled')
  })

  it('filters the entries and shows more of them', async () => {
    getLedgerSummary.mockResolvedValue(SUMMARY)
    listLedgerEntries
      .mockResolvedValueOnce({ items: [entry('1', 'income', 100)], nextCursor: null })
      .mockResolvedValueOnce({ items: [entry('2', 'expense', 100)], nextCursor: 'next' })
      .mockResolvedValueOnce({ items: [entry('3', 'expense', 100)], nextCursor: null })
    const wrapper = await mountView()

    wrapper.findComponent(Select).vm.$emit('update:modelValue', 'expense')
    await flushPromises()
    expect(listLedgerEntries).toHaveBeenLastCalledWith('c-sample', { kind: 'expense', cursor: null })

    const more = wrapper.findAll('button').find((button) => button.text() === 'Show more')
    await more.trigger('click')
    await flushPromises()

    expect(listLedgerEntries).toHaveBeenLastCalledWith('c-sample', {
      kind: 'expense',
      cursor: 'next',
    })
    expect(wrapper.findAll('tbody tr')).toHaveLength(2)
  })

  it('says clearly when there is nothing yet', async () => {
    getLedgerSummary.mockResolvedValue({
      ...SUMMARY,
      cash_minor: 0,
      held_minor: 0,
      yours_minor: 0,
      customers: [],
    })
    listLedgerEntries.mockResolvedValue({ items: [], nextCursor: null })

    const wrapper = await mountView()

    expect(wrapper.text()).toContain('Nobody owes you money right now.')
    expect(wrapper.text()).toContain('There are no entries here yet.')
    expect(wrapper.text()).not.toContain('of it is yours')
  })

  it('keeps one part usable when the other fails', async () => {
    getLedgerSummary.mockRejectedValueOnce(new ApiError(500, 'server_error', 'No totals now.'))
    getLedgerSummary.mockResolvedValueOnce(SUMMARY)
    listLedgerEntries.mockResolvedValue({ items: [entry('1', 'income', 100)], nextCursor: null })
    const wrapper = await mountView()
    expect(wrapper.text()).toContain('No totals now.')
    expect(wrapper.text()).toContain('Entry 1')

    const retry = wrapper.findAll('button').find((button) => button.text() === 'Try again')
    await retry.trigger('click')
    await flushPromises()

    expect(wrapper.findAll('.stat-value')).toHaveLength(4)
  })
})

describe('unpaid bills', () => {
  const bill = (id, more = {}) => ({
    id,
    contact_name: 'Meera',
    reference: 'Bill 7',
    description: 'Chairs',
    entry_date: '2026-11-01',
    amount_minor: 50000,
    open_minor: 50000,
    pay_by: '2026-11-15',
    is_late: true,
    ...more,
  })

  beforeEach(() => {
    getLedgerSummary.mockResolvedValue(SUMMARY)
    listLedgerEntries.mockResolvedValue({ items: [], nextCursor: null })
  })

  it('lists them, and notes money once', async () => {
    listOpenBills.mockResolvedValueOnce({
      currency: 'INR',
      bills: [bill('b1'), bill('b2', { open_minor: 20000, is_late: false })],
    })
    moneyCameIn.mockResolvedValue({ amount_minor: 30050 })
    const wrapper = await mountView()
    const bills = wrapper.findAll('li').filter((row) => row.text().includes('Meera'))

    for (const part of ['Bill 7', 'Chairs', '15 Nov 2026', 'Late']) {
      expect(bills[0].text()).toContain(part)
    }
    expect(bills[1].text()).not.toContain('Late')
    expect(bills[1].text()).toMatch(/₹200\s*of ₹500/)

    await bills[0].find('button').trigger('click')
    const [amount, day] = bills[0].findAll('input')
    expect(amount.element.value).toBe('₹500')
    expect(day.element.value).toMatch(/^\d{4}-\d{2}-\d{2}$/)
    bills[0].findComponent(InputNumber).vm.$emit('update:modelValue', 600)
    await bills[0].find('form').trigger('submit')
    expect(bills[0].text()).toContain('Only ₹500 of this is still open.')
    expect(moneyCameIn).not.toHaveBeenCalled()

    const on = day.element.value
    bills[0].findComponent(InputNumber).vm.$emit('update:modelValue', 300.5)
    bills[0].find('form').trigger('submit')
    bills[0].find('form').trigger('submit')
    await flushPromises()

    expect(moneyCameIn).toHaveBeenCalledTimes(1)
    expect(moneyCameIn).toHaveBeenCalledWith('c-sample', 'b1', {
      amount_minor: 30050,
      on,
      request_id: expect.stringMatching(/^[0-9a-f-]{36}$/),
      paid_by: null,
    })
    expect(wrapper.text()).toContain('₹300.50 from Meera')
    expect(getLedgerSummary).toHaveBeenCalledTimes(2)
  })

  it('offers the import only in a real company', async () => {
    expect((await mountView()).text()).not.toContain('Bring in customers')

    useSessionStore().memberships = [{ ...ME.memberships[0], is_sample: false }]
    expect((await mountView()).text()).toContain('Bring in customers')
  })
})
