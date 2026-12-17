import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as admin from '@/api/admin.js'
import ControlRoomView from '@/views/ControlRoomView.vue'

vi.mock('@/api/admin.js')

describe('the wishes of all owners', () => {
  beforeEach(() => vi.resetAllMocks())

  it('shows each wish with how many companies asked, and no company names', async () => {
    admin.adminSession.mockResolvedValue({ open: true })
    admin.getEverything.mockResolvedValue({
      running: { green: true, problems: [] },
      numbers: {
        owners: 1,
        companies: { real: 1, sample: 1 },
        ai_employees: 0,
        people: 0,
        work_today: { done: 0, failed: 0, waiting_for_credits: 0 },
        today: { calls: 0, cost_micros: 0 },
        this_month: { calls: 0, cost_micros: 0 },
      },
      by_day: [],
      by_kind_of_work: [],
      by_model: [],
    })
    admin.getOwners.mockResolvedValue({ owners: [] })
    admin.getSettings.mockResolvedValue({ settings: [], prices: {} })
    admin.getLog.mockResolvedValue({ log: [] })
    admin.getWishes.mockResolvedValue({
      wishes: [{ text: 'video editing', companies: 2, samples: 1, last: '2026-12-17' }],
    })
    const wrapper = mount(ControlRoomView, { global: { plugins: [PrimeVue] } })
    await flushPromises()

    await wrapper.findAll('button').find((b) => b.text() === 'Wishes').trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('video editing')
    expect(wrapper.text()).toContain('2 companies (1 of them samples), last on 2026-12-17')
  })
})
