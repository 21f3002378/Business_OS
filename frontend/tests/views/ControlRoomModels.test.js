import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as admin from '@/api/admin.js'
import ControlRoomView from '@/views/ControlRoomView.vue'

vi.mock('@/api/admin.js')

describe('all companies and the models', () => {
  beforeEach(() => vi.resetAllMocks())

  it('lists both on their own tabs', async () => {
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
    admin.getCompanies.mockResolvedValue({
      companies: [
        {
          id: 'c1',
          name: 'Pixel Forge',
          kind_of_business: 'software_firm',
          owner: 'o@example.test',
          sample: true,
          archived: false,
          created: '2026-12-16',
        },
      ],
    })
    admin.getModels.mockResolvedValue({
      file: 'routes.json',
      days: 30,
      models: [
        {
          model: 'small',
          provider: 'p',
          local: false,
          tokens_in_per_million: '0.1',
          tokens_out_per_million: '0.5',
        },
      ],
      tiers: {},
      levels: {},
      used: [{ provider: 'p', model: 'small', calls: 3, tokens: 9, cost_micros: 5000 }],
    })
    const wrapper = mount(ControlRoomView, { global: { plugins: [PrimeVue] } })
    await flushPromises()
    const tab = (name) => wrapper.findAll('button').find((b) => b.text() === name)

    await tab('Companies').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('Pixel Forge')
    expect(wrapper.text()).toContain('sample')

    await tab('Models').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('routes.json')
    expect(wrapper.text()).toContain('in 0.1')
    expect(wrapper.text()).toContain('3 calls')
  })
})
