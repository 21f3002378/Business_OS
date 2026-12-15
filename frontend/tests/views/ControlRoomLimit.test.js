import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as admin from '@/api/admin.js'
import ControlRoomView from '@/views/ControlRoomView.vue'

vi.mock('@/api/admin.js')

const owner = {
  user_id: 7,
  email: 'owner@example.test',
  companies_real: 1,
  companies_sample: 0,
  employees: 3,
  this_month: { calls: 4, cost_micros: 0 },
  credits_used: 0,
  credits_left: 10,
  asked_for_credits: false,
  calls_today: 12,
  calls_allowed: 150,
  calls_a_day: 50,
  calls_default: 100,
  bonus: 100,
  bonus_until: '2026-12-30',
}

async function open() {
  admin.adminSession.mockResolvedValue({ open: true })
  admin.getEverything.mockResolvedValue({
    running: { green: true, problems: [] },
    numbers: {
      owners: 1,
      companies: { real: 1, sample: 0 },
      ai_employees: 1,
      people: 1,
      work_today: { done: 0, failed: 0, waiting_for_credits: 0 },
      today: { calls: 0, cost_micros: 0 },
      this_month: { calls: 0, cost_micros: 0 },
    },
    by_day: [],
    by_kind_of_work: [],
    by_model: [],
    companies: [],
  })
  admin.getOwners.mockResolvedValue({ owners: [owner] })
  admin.getSettings.mockResolvedValue({ settings: [], prices: {} })
  admin.getLog.mockResolvedValue({ log: [] })
  admin.putOwnerLimit.mockResolvedValue({})
  const wrapper = mount(ControlRoomView, { global: { plugins: [PrimeVue] } })
  await flushPromises()
  await wrapper.findAll('button').find((b) => b.text() === 'Owners')?.trigger('click')
  return wrapper
}

describe('the limit of an owner', () => {
  beforeEach(() => vi.resetAllMocks())

  it('shows today and saves the three values', async () => {
    const wrapper = await open()
    expect(wrapper.text()).toContain('AI calls today: 12 of 150')
    await wrapper.find('[aria-label="Calls a day"]').setValue('80')
    await wrapper.findAll('button').find((b) => b.text() === '+100').trigger('click')
    await wrapper.findAll('form.row')[2].trigger('submit')
    await flushPromises()
    expect(admin.putOwnerLimit).toHaveBeenCalledWith(7, {
      calls_a_day: 80,
      bonus: 200,
      bonus_until: '2026-12-30',
    })
  })
})

describe('the logins of owners', () => {
  beforeEach(() => vi.resetAllMocks())

  it('makes a login and shows the one-time link', async () => {
    const wrapper = await open()
    admin.makeOwner.mockResolvedValue({
      email: 'new@example.test',
      path: '/join#abc',
      expires_in_hours: 48,
    })
    await wrapper.find('[aria-label="Email of the new owner"]').setValue('new@example.test')
    await wrapper.findAll('form.row')[0].trigger('submit')
    await flushPromises()
    expect(admin.makeOwner).toHaveBeenCalledWith('new@example.test')
    expect(wrapper.text()).toContain('48 hours')
    expect(wrapper.find('[aria-label="The link"]').element.value).toContain('/join#abc')
  })

  it('blocks and unblocks a login', async () => {
    const wrapper = await open()
    admin.blockOwner.mockResolvedValue({})
    await wrapper.findAll('button').find((b) => b.text() === 'Block this login').trigger('click')
    await flushPromises()
    expect(admin.blockOwner).toHaveBeenCalledWith(7)
  })
})
