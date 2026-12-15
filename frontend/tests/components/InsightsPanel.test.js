import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { getInsights } from '@/api/overview.js'
import InsightsPanel from '@/components/home/InsightsPanel.vue'

vi.mock('@/api/overview.js', () => ({ getInsights: vi.fn() }))

const insight = (key, unit, rows, why_not = null) => ({
  key,
  label: key,
  unit,
  since: null,
  enough: !why_not,
  why_not,
  rows,
})

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
})

describe('InsightsPanel', () => {
  it('shows three at most, each in its unit, and why one says nothing', async () => {
    getInsights.mockResolvedValue({
      currency: 'INR',
      insights: [
        insight('Best sellers', 'money', [
          { name: 'Rose candle', value: 450000, before: 90000, note: '10 pcs sold' },
        ]),
        insight('Not selling', 'count', [], 'Only 3 sales in 30 days. Too little to say.'),
        insight('Third', 'count', [{ name: 'Gift box', value: 4, before: null, note: null }]),
        insight('Fourth', 'count', []),
      ],
    })

    const wrapper = mount(InsightsPanel, {
      props: { companyId: 'c-a' },
      global: { plugins: [PrimeVue] },
    })
    await flushPromises()

    expect(wrapper.text()).toContain('₹4,500')
    expect(wrapper.text()).toContain('10 pcs sold · before: ₹900')
    expect(wrapper.text()).toContain('Too little to say.')
    expect(wrapper.text()).toContain('Gift box')
    expect(wrapper.text()).not.toContain('Fourth')
  })
})
