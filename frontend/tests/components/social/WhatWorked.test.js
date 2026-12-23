import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import * as api from '@/api/social.js'
import ExportUpload from '@/components/social/ExportUpload.vue'
import WhatWorked from '@/components/social/WhatWorked.vue'
import { useSocialStore } from '@/stores/social.js'

import { NUMBERS } from '../../social.js'

vi.mock('@/api/social.js', () => ({
  getNumbers: vi.fn(),
  lookAtExport: vi.fn(),
  saveExport: vi.fn(),
}))

const Chart = { props: ['type', 'data', 'options'], template: '<div class="chart-stub" />' }

const READ = {
  platform: 'youtube',
  platform_name: 'YouTube',
  sheet_id: 's1',
  name: 'Table data',
  rows: 12,
  matched: 4,
  created_at: '2027-01-20T05:00:00Z',
}
const WORKED = {
  ...NUMBERS,
  exports: [READ],
  lines: ['Short clips had 3 times the views of long videos on average in the last 30 days.'],
  answers: [
    {
      result_id: 'r1',
      question: 'Views by kind, last 30 days',
      chart: {
        type: 'bar',
        title: 'Views by kind',
        labels: ['Short clip', 'Long video'],
        series: [{ label: 'Views', values: [3000, 1000], kind: 'actual' }],
        unit: 'count',
      },
      columns: [
        { key: 'kind', label: 'Kind', kind: 'text' },
        { key: 'views', label: 'Views', kind: 'number' },
      ],
      rows: [
        { kind: 'Short clip', views: 3000 },
        { kind: 'Long video', views: 1000 },
      ],
      sentences: ['Short clips had 75% of the views.'],
    },
    {
      result_id: 'r2',
      question: 'Top 5 posts by views',
      chart: { type: 'table' },
      columns: [{ key: 'title', label: 'Post', kind: 'text' }],
      rows: [{ title: 'Diet talk' }],
      sentences: [],
    },
  ],
}

beforeEach(() => {
  vi.resetAllMocks()
  vi.useFakeTimers({ shouldAdvanceTime: true })
  setActivePinia(createPinia())
  useSocialStore().companyId = 'c1'
})
afterEach(() => vi.useRealTimers())

async function open() {
  const wrapper = mount(WhatWorked, { global: { plugins: [PrimeVue], stubs: { Chart } } })
  await flushPromises()
  return wrapper
}

describe('WhatWorked', () => {
  it('says what appears here before any export', async () => {
    api.getNumbers.mockResolvedValue(NUMBERS)
    const wrapper = await open()
    expect(wrapper.text()).toContain('Add an export')
    expect(wrapper.text()).toContain('LinkedIn gives .xls')
    expect(wrapper.text()).toContain('Nothing yet.')
  })

  it("shows code's lines, the charts and the exports read", async () => {
    api.getNumbers.mockResolvedValue(WORKED)
    const wrapper = await open()
    expect(wrapper.find('.lines').text()).toContain('Short clips had 3 times the views')
    expect(wrapper.text()).toContain('Zoya reads these lines')
    expect(wrapper.text()).toContain('12 rows read, 4 of them our posts')
    expect(wrapper.findAll('.answer')).toHaveLength(2)
    expect(wrapper.find('.chart-stub').exists()).toBe(true)
    expect(wrapper.findAll('.answer')[1].find('table').text()).toContain('Diet talk')
  })

  it('asks again after Save until the export is read', async () => {
    api.getNumbers
      .mockResolvedValueOnce(NUMBERS)
      .mockResolvedValueOnce(NUMBERS)
      .mockResolvedValue(WORKED)
    const wrapper = await open()
    wrapper.findComponent(ExportUpload).vm.$emit('saved', { sheet_id: 's1' })
    await flushPromises()
    expect(wrapper.text()).toContain('Reading the export…')
    await vi.advanceTimersByTimeAsync(3100)
    await vi.advanceTimersByTimeAsync(3100)
    await flushPromises()
    expect(wrapper.text()).not.toContain('Reading the export…')
    expect(wrapper.text()).toContain('Short clips had 3 times the views')
    const asked = api.getNumbers.mock.calls.length
    await vi.advanceTimersByTimeAsync(10000)
    expect(api.getNumbers.mock.calls.length).toBe(asked)
  })
})
