import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import InputNumber from 'primevue/inputnumber'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { changeTrust } from '@/api/members.js'
import EmployeeSupervision from '@/components/office/EmployeeSupervision.vue'
import TrustLevels from '@/components/office/TrustLevels.vue'

vi.mock('@/api/members.js', () => ({ changeTrust: vi.fn(), takeStep: vi.fn() }))

const NO_RECORD = { approved: 0, changed: 0, rejected: 0, done_alone: 0, marked_wrong: 0 }
const trust = (changes = {}) => ({
  tool_key: 'buy',
  label: 'Order supplies',
  costs_money: true,
  level: 'ask',
  limit_amount_minor: null,
  general_limit_minor: null,
  next_level: 'report',
  why_not: null,
  record: NO_RECORD,
  ...changes,
})
const BASE = { companyId: 'c1', memberId: 'ceo', name: 'Aditi', currency: 'INR' }

let wrapper

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
})

function open(...all) {
  wrapper = mount(TrustLevels, {
    props: { ...BASE, trust: all },
    global: { plugins: [PrimeVue] },
  })
}
const button = (label) => wrapper.findAll('button').find((b) => b.text() === label)
const words = () => wrapper.text().replace(/\s+/g, ' ')

describe('TrustLevels', () => {
  it('shows the record above the button', () => {
    open(trust({ record: { approved: 4, changed: 1, rejected: 0, done_alone: 0, marked_wrong: 1 } }))

    expect(words()).toContain('Aditi asks you every time.')
    const html = wrapper.html()
    const record = html.indexOf('So far: 4 approved, 1 changed, 1 marked as wrong.')
    expect(record).toBeGreaterThan(0)
    expect(record).toBeLessThan(html.indexOf('Do it and tell me'))
    expect(button('Do it without telling me')).toBeUndefined()
  })

  it('says what will happen and needs an amount before anything changes', async () => {
    open(trust())
    await button('Do it and tell me').trigger('click')

    expect(words()).toContain('Aditi does this without your yes. You read it on the home screen')
    expect(button('Yes, from now on').attributes('disabled')).toBeDefined()
    expect(changeTrust).not.toHaveBeenCalled()

    wrapper.getComponent(InputNumber).vm.$emit('update:modelValue', 5000)
    await flushPromises()
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(changeTrust).toHaveBeenCalledWith('c1', 'ceo', {
      tool_key: 'buy',
      level: 'report',
      limit_amount_minor: 500000,
    })
    expect(wrapper.emitted('changed')).toHaveLength(1)
  })

  it('asks for no amount where no money is spent', async () => {
    open(trust({ costs_money: false }))
    await button('Do it and tell me').trigger('click')
    expect(wrapper.findComponent(InputNumber).exists()).toBe(false)

    await wrapper.get('form').trigger('submit')
    expect(changeTrust.mock.calls[0][2].limit_amount_minor).toBeNull()
  })

  it('takes it back with one click', async () => {
    open(trust({ level: 'allow', next_level: null, limit_amount_minor: 500000 }))
    expect(words()).toContain('Aditi does it without asking, up to ₹5,000.')
    expect(words()).toContain('Above that, Aditi asks you.')

    await button('Ask me again').trigger('click')
    await flushPromises()
    await button('Tell me again').trigger('click')

    expect(changeTrust.mock.calls.map(([, , change]) => change.level)).toEqual(['ask', 'report'])
  })

  it('warns when the rule for everybody is stricter', () => {
    open(trust({ level: 'report', limit_amount_minor: 500000, general_limit_minor: 100000 }))

    expect(words()).toContain('Your rule for everybody has a lower amount, ₹1,000. That one counts.')
  })

  it('says why there is no next step', () => {
    open(trust({ next_level: null, why_not: 'Aditi is on probation and asks before every change.' }))

    expect(words()).toContain('on probation')
    expect(wrapper.findAll('button')).toHaveLength(0)
  })

  it('shows what the server says when it refuses', async () => {
    changeTrust.mockRejectedValue(new Error('One step at a time.'))
    open(trust({ costs_money: false }))
    await button('Do it and tell me').trigger('click')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(words()).toContain('One step at a time.')
    expect(wrapper.emitted('changed')).toBeUndefined()
  })
})

describe('results in the profile', () => {
  const performance = {
    done: 12,
    answered: 9,
    approved_at_once: 7,
    marked: null,
    marked_right: null,
    cost_micros: 12300,
  }
  const evidence = {
    done: 12,
    approved: 8,
    changed: 1,
    rejected: 0,
    waiting: 0,
    corrected: 0,
    marked_right: 1,
    marked_wrong: 0,
  }
  const show = (changes) =>
    (wrapper = mount(EmployeeSupervision, {
      props: {
        ...BASE,
        status: 'active',
        supervision: {
          evidence,
          steps: [],
          started_on: null,
          ended_on: null,
          currency: 'INR',
          trust: [],
          performance: { ...performance, ...changes },
        },
      },
      global: { plugins: [PrimeVue] },
    }))

  it('counts, and leaves out what says too little', () => {
    show()
    expect(words()).toContain('Approved at once7 of 9')
    expect(words()).toContain('Cost of the AI this monthabout $0.0123')
    expect(words()).not.toContain('Marked as right')
  })

  it('shows nothing when there is nothing to say', () => {
    show({ answered: null, approved_at_once: null, cost_micros: 0 })
    expect(wrapper.find('.results').exists()).toBe(false)
  })
})
