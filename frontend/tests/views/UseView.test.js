import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import ToggleSwitch from 'primevue/toggleswitch'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { getMoneyInWays } from '@/api/ledger.js'
import {
  getFollowUpDays,
  getRecipes,
  getUse,
  putBudget,
  putFollowUpDays,
  putRecipe,
} from '@/api/use.js'
import FollowUpDays from '@/components/control/FollowUpDays.vue'
import MoneyByWay from '@/components/money/MoneyByWay.vue'
import WhatRuns from '@/components/control/WhatRuns.vue'
import { useSessionStore } from '@/stores/session.js'
import UseView from '@/views/UseView.vue'

import { ME } from '../helpers.js'

vi.mock('@/api/ledger.js', () => ({ getMoneyInWays: vi.fn() }))
// The version line of the follow-up days is tested in FollowUpDays.test.js
vi.mock('@/api/definitions.js', () => ({ getHistory: vi.fn(() => new Promise(() => {})) }))
vi.mock('@/api/use.js', () => ({
  getFollowUpDays: vi.fn(),
  getRecipes: vi.fn(),
  getUse: vi.fn(),
  putBudget: vi.fn(),
  putFollowUpDays: vi.fn(),
  putRecipe: vi.fn(),
}))

let wrapper

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = ME.user
  session.memberships = ME.memberships
})

afterEach(() => wrapper?.unmount())

const text = () => wrapper.text().replace(/\s+/g, ' ')
const show = async (component, props = {}) => {
  wrapper = mount(component, { props, global: { plugins: [PrimeVue] } })
  await flushPromises()
}

const sum = (calls, credits) => ({ calls, tokens: calls * 100, credits })
const use = (changes = {}) => ({
  credits_on: false,
  today: sum(3, 0),
  month: sum(42, 0),
  forecast: 80,
  by_day: [
    { day: '2026-12-15', ...sum(2, 0) },
    { day: '2026-12-16', ...sum(3, 0) },
  ],
  by_member: [
    {
      member_id: 'isha',
      name: 'Isha',
      title: 'Inventory Manager',
      kind: 'ai',
      department: 'Inventory',
      ...sum(42, 0),
    },
  ],
  by_department: [{ name: 'Inventory', ...sum(42, 0) }],
  by_level: [],
  by_kind: [],
  budget: { monthly_credits: null, spent: 0, near: false },
  ...changes,
})

describe('the Use page', () => {
  it('counts AI calls while credits are off, and says that nothing is stopped', async () => {
    getUse.mockResolvedValue(use())
    await show(UseView)

    expect(wrapper.find('.big').text()).toBe('42 AI calls')
    expect(text()).toContain('about 80 AI calls by the end of the month')
    expect(text()).toContain('Credits are off, so nothing is stopped.')
    expect(text()).toContain('Isha')
    expect(wrapper.findAll('.slot')).toHaveLength(2)
    expect(text()).not.toContain('By kind of work')
  })

  it('counts credits while they are on', async () => {
    getUse.mockResolvedValue(
      use({
        credits_on: true,
        month: sum(42, 120),
        budget: { monthly_credits: 200, spent: 120, near: false },
      }),
    )
    await show(UseView)

    expect(wrapper.find('.big').text()).toBe('120 credits')
    expect(text()).toContain('120 of 200 credits used this month.')
  })

  it('saves a budget, and no budget when the field is empty', async () => {
    getUse.mockResolvedValue(use())
    putBudget.mockResolvedValue({ monthly_credits: 300, spent: 0, near: false })
    await show(UseView)

    await wrapper.find('input').setValue('300')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(putBudget).toHaveBeenLastCalledWith('c-sample', 300)

    putBudget.mockResolvedValue({ monthly_credits: null, spent: 0, near: false })
    await wrapper.find('input').setValue('')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(putBudget).toHaveBeenLastCalledWith('c-sample', null)
  })

  it('does not send a budget that is no whole number', async () => {
    getUse.mockResolvedValue(use())
    await show(UseView)

    await wrapper.find('input').setValue('a lot')
    await wrapper.find('form').trigger('submit')
    expect(putBudget).not.toHaveBeenCalled()
    expect(text()).toContain('Write a whole number of credits')
  })
})

describe('what runs by itself', () => {
  const monday = {
    key: 'weekly',
    enabled: true,
    when: 'Every Monday at 8:00',
    what: 'Check the stock',
    who: ['Isha', 'Aditi'],
    waits_for_a_post: false,
  }

  it('shows when and who, and switches off', async () => {
    getRecipes.mockResolvedValue({ recipes: [monday] })
    putRecipe.mockResolvedValue({ ...monday, enabled: false })
    await show(WhatRuns, { companyId: 'c-sample' })

    expect(text()).toContain('Every Monday at 8:00')
    expect(text()).toContain('Isha, then Aditi')
    const toggle = wrapper.findComponent(ToggleSwitch)
    toggle.vm.$emit('update:modelValue', false)
    await flushPromises()

    expect(putRecipe).toHaveBeenCalledWith('c-sample', 'weekly', false)
    expect(wrapper.findComponent(ToggleSwitch).props('modelValue')).toBe(false)
  })

  it('cannot switch what waits for a post', async () => {
    getRecipes.mockResolvedValue({
      recipes: [{ ...monday, enabled: false, waits_for_a_post: true }],
    })
    await show(WhatRuns, { companyId: 'c-sample' })

    expect(wrapper.findComponent(ToggleSwitch).props('disabled')).toBe(true)
  })
})

describe('the two small screens', () => {
  it('saves the days until a quote is followed up', async () => {
    getFollowUpDays.mockResolvedValue({ days: 7 })
    putFollowUpDays.mockResolvedValue({ days: 12 })
    await show(FollowUpDays, { companyId: 'c-sample' })

    expect(wrapper.find('input').element.value).toBe('7')
    await wrapper.find('input').setValue('12')
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(putFollowUpDays).toHaveBeenCalledWith('c-sample', 12)
    expect(text()).toContain('after 12 days')
  })

  it('refuses 61 days', async () => {
    getFollowUpDays.mockResolvedValue({ days: 7 })
    await show(FollowUpDays, { companyId: 'c-sample' })

    await wrapper.find('input').setValue('61')
    await wrapper.find('form').trigger('submit')
    expect(putFollowUpDays).not.toHaveBeenCalled()
  })

  it('shows the money of the month by way', async () => {
    getMoneyInWays.mockResolvedValue({
      currency: 'INR',
      total_minor: 150000,
      ways: [
        { paid_by: 'upi', amount_minor: 100000 },
        { paid_by: null, amount_minor: 50000 },
      ],
    })
    await show(MoneyByWay, { companyId: 'c-sample' })

    expect(text()).toContain('UPI')
    expect(text()).toContain('Way not written down')
    expect(text()).toContain('1,500')
  })
})
