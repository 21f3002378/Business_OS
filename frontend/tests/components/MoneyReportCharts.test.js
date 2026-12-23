import { mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { describe, expect, it } from 'vitest'

import MoneyReport from '@/components/results/MoneyReport.vue'

const Chart = { props: ['type', 'data'], template: '<div class="stub" />' }

const BASE = {
  headline: 'You earned more than you spent.',
  advice: '',
  words_by: 'ai',
  currency: 'INR',
  came_in: [{ key: 'sales', label: 'Sales', amount_minor: 100000 }],
  went_out: [],
  owing: [],
  in_minor: 100000,
  out_minor: 0,
  cash_minor: 100000,
  held_minor: 0,
  promised_minor: 0,
  free_minor: 100000,
  owed_to_you_minor: 0,
  key_numbers: [],
  since: '2026-12-01',
  day: '2026-12-08',
}

const show = (result) =>
  mount(MoneyReport, { props: { result }, global: { plugins: [PrimeVue], stubs: { Chart } } })

describe('MoneyReport charts', () => {
  it('shows the charts of the week under the report', () => {
    const wrapper = show({
      ...BASE,
      charts: [
        {
          result_id: 'r1',
          title: 'Which service earns most per hour?',
          sentences: ['Logo earns most.'],
          columns: [],
          rows: [],
          chart: {
            type: 'bar',
            title: 'x',
            labels: ['Logo'],
            series: [{ label: 'An hour', values: [50000], kind: 'actual' }],
            unit: 'money',
          },
        },
      ],
    })
    expect(wrapper.text()).toContain('Which service earns most per hour?')
    expect(wrapper.text()).toContain('Logo earns most.')
    expect(wrapper.find('.stub').exists()).toBe(true)
  })

  it('looks as before without charts', () => {
    expect(show(BASE).find('.stub').exists()).toBe(false)
    expect(show({ ...BASE, charts: [] }).find('.chart').exists()).toBe(false)
  })
})
