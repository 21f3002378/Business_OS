import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as admin from '@/api/admin.js'
import ControlRoomView from '@/views/ControlRoomView.vue'

vi.mock('@/api/admin.js')

describe('the wrong results of all owners (S34-04)', () => {
  beforeEach(() => vi.resetAllMocks())

  it('lists each wrong result and asks again for one post', async () => {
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
    admin.getWrongResults.mockResolvedValue({
      rows: [
        {
          role: 'receptionist',
          work: 'ab.fill_form.order',
          on: '2026-12-21',
          is_sample: true,
          words: 'It missed the deadline',
          task: '0123456789abcdef',
        },
      ],
      roles: ['receptionist', 'support_agent'],
    })
    const wrapper = mount(ControlRoomView, { global: { plugins: [PrimeVue] } })
    await flushPromises()

    await wrapper.findAll('button').find((b) => b.text() === 'Wrong results').trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('receptionist')
    expect(wrapper.text()).toContain('sample: It missed the deadline')
    expect(wrapper.text()).toContain('task 01234567')
    expect(admin.getWrongResults).toHaveBeenCalledWith('')

    await wrapper.find('select').setValue('support_agent')
    await flushPromises()
    expect(admin.getWrongResults).toHaveBeenLastCalledWith('support_agent')
  })
})
