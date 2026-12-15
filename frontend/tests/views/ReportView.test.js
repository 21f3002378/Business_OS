import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { getReport } from '@/api/overview.js'
import { useSessionStore } from '@/stores/session.js'
import { useTalkStore } from '@/stores/talk.js'
import ReportView from '@/views/ReportView.vue'

import { ME } from '../helpers.js'

vi.mock('@/api/overview.js', () => ({ getReport: vi.fn() }))

const REPORT = {
  kind: 'quarter',
  back: 1,
  start: '2026-07-01',
  end: '2026-09-30',
  currency: 'INR',
  earned: [{ key: 'sales', label: 'Sales', amount_minor: 5000000 }],
  earned_minor: 5000000,
  spent: [{ key: 'rent', label: 'Rent', amount_minor: 1200000 }],
  spent_minor: 1200000,
  left_over_minor: 3800000,
  from_held_minor: 0,
  paid_ahead_minor: 250000,
  given_back_minor: 0,
  from_owner_minor: 0,
  cash_start_minor: 100000,
  cash_end_minor: 4150000,
  owed_to_you_minor: 700000,
  you_owe_minor: 0,
  held_minor: 250000,
  records_since: '2026-08-10',
}

beforeEach(() => {
  vi.resetAllMocks()
  sessionStorage.clear()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = ME.user
  session.memberships = ME.memberships
})

async function mountReport(path) {
  const page = { template: '<p />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/money', name: 'money', component: page },
      { path: '/money/report', name: 'report', component: ReportView },
    ],
  })
  await router.push(path)
  const wrapper = mount(ReportView, { global: { plugins: [PrimeVue, router] } })
  await flushPromises()
  return { wrapper, router }
}

describe('ReportView', () => {
  it('shows the time of the address, what is not a cost apart, and since when', async () => {
    getReport.mockResolvedValue(REPORT)
    const { wrapper } = await mountReport('/money/report?kind=quarter&back=1')

    expect(getReport).toHaveBeenCalledWith('c-sample', 'quarter:1')
    expect(wrapper.text()).toContain('This is not a balance sheet.')
    expect(wrapper.text()).toContain('records only since 10 Aug 2026')
    expect(wrapper.text()).toContain('₹38,000')
    expect(wrapper.text()).toContain('Paid ahead by customers, not earned yet')
    expect(wrapper.text()).not.toContain('Put in by the owner')
  })

  it('asks for this month when the address says nothing sensible', async () => {
    getReport.mockResolvedValue(REPORT)
    await mountReport('/money/report?kind=year&back=9')

    expect(getReport).toHaveBeenCalledWith('c-sample', 'month:0')
  })

  it('changes the time and offers to talk about it', async () => {
    getReport.mockResolvedValue(REPORT)
    const { wrapper, router } = await mountReport('/money/report')
    const button = (label) => wrapper.findAll('button').find((each) => each.text() === label)

    await button('Last quarter').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ kind: 'quarter', back: '1' })

    await button('Talk about it').trigger('click')
    expect(useTalkStore().open).toBe(true)
    expect(useTalkStore().draft).toBe('How did last quarter go?')
  })

  it('says when nobody wrote anything down for the time', async () => {
    getReport.mockResolvedValue({ ...REPORT, records_since: null })
    const { wrapper } = await mountReport('/money/report')

    expect(wrapper.text()).toContain('Nobody has written down any money for this time.')
  })
})
