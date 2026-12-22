import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import {
  askTara,
  listExamples,
  listResults,
  latestPriceCheck,
  listSheets,
  lookAtSheet,
  putSheetAway,
  resultOfTask,
  saveSheet,
} from '@/api/analysis.js'
import { addAiPost, listPosts } from '@/api/posts.js'
import { useSessionStore } from '@/stores/session.js'
import NumbersView from '@/views/NumbersView.vue'

import { ME } from '../helpers.js'

vi.mock('@/api/analysis.js', () => ({
  askTara: vi.fn(),
  listExamples: vi.fn(),
  listResults: vi.fn(),
  latestPriceCheck: vi.fn(),
  listSheets: vi.fn(),
  lookAtSheet: vi.fn(),
  putSheetAway: vi.fn(),
  resultOfTask: vi.fn(),
  saveSheet: vi.fn(),
  excelUrl: () => '/x.xlsx',
  fileAsText: vi.fn(async () => 'AAAA'),
}))
vi.mock('@/api/posts.js', () => ({ listPosts: vi.fn(), addAiPost: vi.fn() }))

const Chart = { props: ['type', 'data', 'options'], template: '<div class="stub" />' }

const ANSWER = {
  id: 'r1',
  seq: 1,
  question: 'Are my sales going up?',
  state: 'answered',
  table_columns: [{ key: 'name', label: 'Week', kind: 'text' }],
  table_rows: [{ name: 'W1' }],
  chart: { type: 'line', title: 'Trend', labels: ['W1'], series: [{ label: 'Sales', values: [5], kind: 'actual' }], unit: 'count' },
  sentences: ['Sales went up by 4%.'],
  plain: false,
}
const TARA = { posts: [{ key: 'analyst', holder: 'ai' }] }

beforeEach(() => {
  vi.resetAllMocks()
  vi.useFakeTimers({ shouldAdvanceTime: true })
  sessionStorage.clear()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = ME.user
  session.memberships = ME.memberships
  listPosts.mockResolvedValue(TARA)
  listExamples.mockResolvedValue({ examples: ['Which product sells least?'] })
  listResults.mockResolvedValue({ results: [] })
  listSheets.mockResolvedValue({ sheets: [] })
  latestPriceCheck.mockResolvedValue({ result: null })
})
afterEach(() => vi.useRealTimers())

async function open() {
  const page = { template: '<p />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/money', name: 'money', component: page },
      { path: '/money/numbers', name: 'numbers', component: NumbersView },
    ],
  })
  await router.push('/money/numbers')
  const wrapper = mount(NumbersView, { global: { plugins: [PrimeVue, router], stubs: { Chart } } })
  await flushPromises()
  return wrapper
}

const press = (wrapper, label) =>
  wrapper.findAll('button').find((each) => each.text() === label)

describe('NumbersView', () => {
  it('asks, says Tara is working, then shows the answer card', async () => {
    askTara.mockResolvedValue({ task_id: 't1' })
    resultOfTask.mockResolvedValueOnce({ result: null }).mockResolvedValue({ result: ANSWER })
    const wrapper = await open()
    await wrapper.find('input[aria-label="Your question"]').setValue('Are my sales going up?')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(askTara).toHaveBeenCalledWith('c-sample', 'Are my sales going up?')
    expect(wrapper.text()).toContain('Tara is working it out')
    await vi.advanceTimersByTimeAsync(2100)
    await vi.advanceTimersByTimeAsync(2100)
    await flushPromises()
    expect(wrapper.text()).toContain('Sales went up by 4%.')
    expect(wrapper.text()).not.toContain('Tara is working it out')
    expect(wrapper.find('.stub').exists()).toBe(true)
    expect(wrapper.text()).toContain('Download as Excel')
  })

  it('an example question asks at once', async () => {
    askTara.mockResolvedValue({ task_id: 't1' })
    resultOfTask.mockResolvedValue({ result: null })
    const wrapper = await open()
    await press(wrapper, 'Which product sells least?').trigger('click')
    expect(askTara).toHaveBeenCalledWith('c-sample', 'Which product sells least?')
  })

  it('shows the cards of the newest price check', async () => {
    latestPriceCheck.mockResolvedValue({ result: { average_an_hour_minor: 0, cards: [] } })
    const wrapper = await open()
    expect(wrapper.text()).toContain('Prices')
  })

  it('without Tara the page offers to add her', async () => {
    listPosts.mockResolvedValue({ posts: [] })
    addAiPost.mockResolvedValue({})
    const wrapper = await open()
    expect(wrapper.text()).toContain('Tara, the Analyst, answers questions about your numbers.')
    expect(wrapper.find('form').exists()).toBe(false)
    listPosts.mockResolvedValue(TARA)
    await press(wrapper, 'Add Tara').trigger('click')
    await flushPromises()
    expect(addAiPost).toHaveBeenCalledWith('c-sample', 'analyst')
    expect(wrapper.find('form').exists()).toBe(true)
  })

  it('shows earlier answers folded, and opens one', async () => {
    listResults.mockResolvedValue({ results: [ANSWER] })
    const wrapper = await open()
    expect(wrapper.text()).toContain('Earlier answers')
    expect(wrapper.find('.stub').exists()).toBe(false)
    await wrapper.find('.fold').trigger('click')
    expect(wrapper.find('.stub').exists()).toBe(true)
  })

  it('looks at a sheet, then saves it', async () => {
    lookAtSheet.mockResolvedValue({
      file_name: 'd.csv',
      sheet: null,
      sheet_names: [],
      columns: [{ key: 'day', label: 'Day', kind: 'date', allowed: ['date', 'text'] }],
      rows: [['2026-01-01']],
      row_count: 1,
      problems: [],
    })
    saveSheet.mockResolvedValue({})
    const wrapper = await open()
    const input = wrapper.find('input[type="file"]')
    Object.defineProperty(input.element, 'files', { value: [new File(['x'], 'd.csv')] })
    await input.trigger('change')
    await flushPromises()
    expect(saveSheet).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('1 rows')
    await press(wrapper, 'Save as a sheet').trigger('click')
    await flushPromises()
    expect(saveSheet).toHaveBeenCalledWith(
      'c-sample',
      expect.objectContaining({ name: 'd', kinds: { day: 'date' } }),
    )
  })

  it('asks before a sheet is put away', async () => {
    listSheets.mockResolvedValue({
      sheets: [{ id: 's1', name: 'Market days', row_count: 5, state: 'active' }],
    })
    putSheetAway.mockResolvedValue({})
    const wrapper = await open()
    await press(wrapper, 'Put away').trigger('click')
    expect(putSheetAway).not.toHaveBeenCalled()
    await press(wrapper, 'Yes, put away').trigger('click')
    expect(putSheetAway).toHaveBeenCalledWith('c-sample', 's1')
  })
})
