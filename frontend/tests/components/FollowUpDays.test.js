import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { getHistory } from '@/api/definitions.js'
import { getFollowUpDays, putFollowUpDays } from '@/api/use.js'
import FollowUpDays from '@/components/control/FollowUpDays.vue'

import { historyLine, QUOTE_HISTORY } from '../definitions.js'

vi.mock('@/api/use.js', () => ({ getFollowUpDays: vi.fn(), putFollowUpDays: vi.fn() }))
vi.mock('@/api/definitions.js', () => ({ getHistory: vi.fn() }))

let wrapper

beforeEach(() => {
  vi.resetAllMocks()
  getFollowUpDays.mockResolvedValue({ days: 5 })
})

afterEach(() => wrapper?.unmount())

async function show() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: FollowUpDays },
      { path: '/control/workflows', name: 'workflows', component: FollowUpDays },
    ],
  })
  await router.push('/')
  wrapper = mount(FollowUpDays, {
    props: { companyId: 'c1' },
    global: { plugins: [PrimeVue, router] },
  })
  await flushPromises()
}

describe('the follow-up days, a version of the quote workflow (S47-10)', () => {
  it('names the version in use and leads to Workflows', async () => {
    getHistory.mockResolvedValue(QUOTE_HISTORY)
    await show()
    expect(getHistory).toHaveBeenCalledWith('c1', 'workflow', 'quote')
    expect(wrapper.text()).toContain('Version 2 of this workflow.')
    expect(wrapper.find('a').attributes('href')).toBe('/control/workflows?open=quote')
  })

  it('reads the version again after a save', async () => {
    getHistory.mockResolvedValue(QUOTE_HISTORY)
    putFollowUpDays.mockResolvedValue({ days: 4 })
    await show()
    getHistory.mockResolvedValue({
      ...QUOTE_HISTORY,
      history: [historyLine(3, { in_use: true }), ...QUOTE_HISTORY.history],
    })
    await wrapper.find('input').setValue('4')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(putFollowUpDays).toHaveBeenCalledWith('c1', 4)
    expect(wrapper.text()).toContain('Version 3 of this workflow.')
  })

  it('works without the line when the version cannot be read', async () => {
    getHistory.mockRejectedValue(new Error('No.'))
    await show()
    expect(wrapper.find('input').element.value).toBe('5')
    expect(wrapper.text()).not.toContain('of this workflow')
  })
})
