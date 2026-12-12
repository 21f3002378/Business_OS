import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import Select from 'primevue/select'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '@/api/client.js'
import { getLedgerSummary, listLedgerEntries } from '@/api/ledger.js'
import { useSessionStore } from '@/stores/session.js'
import MoneyView from '@/views/MoneyView.vue'

import { ME } from '../helpers.js'

vi.mock('@/api/ledger.js', () => ({ getLedgerSummary: vi.fn(), listLedgerEntries: vi.fn() }))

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
})

async function mountView() {
  const wrapper = mount(MoneyView, { global: { plugins: [PrimeVue] } })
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
        entry('3', 'receivable', 419400),
        entry('4', 'commitment', 880000, { status: 'cancelled' }),
      ],
      nextCursor: null,
    })

    const wrapper = await mountView()

    expect(getLedgerSummary).toHaveBeenCalledWith('c-sample')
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
