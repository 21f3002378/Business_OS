import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import Select from 'primevue/select'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '@/api/client.js'
import { getOrgGraph } from '@/api/companies.js'
import { getRules, setRule } from '@/api/control.js'
import { ruleOptions } from '@/lib/labels.js'
import { useSessionStore } from '@/stores/session.js'
import RulesView from '@/views/RulesView.vue'

import { ME, ORG_GRAPH } from '../helpers.js'

vi.mock('@/api/companies.js', () => ({ getOrgGraph: vi.fn() }))
vi.mock('@/api/control.js', () => ({
  getRules: vi.fn(),
  listDecisions: vi.fn(),
  setRule: vi.fn(),
}))

let wrapper

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = ME.user
  session.memberships = ME.memberships
  getOrgGraph.mockResolvedValue(ORG_GRAPH)
})

afterEach(() => wrapper?.unmount())

const text = () => wrapper.text().replace(/\s+/g, ' ')
const button = (label) => wrapper.findAll('button').find((b) => b.text() === label)

const ORDER = { tool_key: 'buy', label: 'Order supplies', costs_money: true }
const NOTE = { tool_key: 'note', label: 'Note reminders', costs_money: false }
const rule = (changes) => ({
  id: 'p1',
  tool_key: 'buy',
  rule: 'report',
  applies_to: 'all',
  target: '',
  limit_amount_minor: 500000,
  limit_quantities: { wax: '20' },
  ...changes,
})
const rules = (...policies) => ({ currency: 'INR', actions: [ORDER, NOTE], policies })

async function show(found) {
  getRules.mockResolvedValue(found)
  wrapper = mount(RulesView, { attachTo: document.body, global: { plugins: [PrimeVue] } })
  await flushPromises()
}

/** Choose in the first form. */
async function choose(label) {
  const { value } = ruleOptions.find((option) => option.label === label)
  wrapper.findComponent(Select).vm.$emit('update:modelValue', value)
  await flushPromises()
}

async function save() {
  await wrapper.find('form').trigger('submit')
  await flushPromises()
}

describe('rules', () => {
  it('asks for everything until the owner says otherwise', async () => {
    await show(rules())

    const [order, note] = wrapper.findAll('form').map((form) => form.text())
    expect(order).toContain('Order supplies')
    expect(order).toContain('Ask me')
    expect(order).not.toContain('above')
    expect(note).toContain('Note reminders')
    expect(text()).toContain('An employee on probation asks you before every change')
    expect(text()).toContain('Hiring somebody always needs your yes.')
    expect(button('Save').element.disabled).toBe(true)
  })

  it('saves a choice without losing a limit that is not on screen', async () => {
    await show(rules(rule()))
    expect(wrapper.find('input').element.value).toContain('5,000')
    setRule.mockResolvedValue(rule({ rule: 'allow' }))
    getRules.mockResolvedValue(rules(rule({ rule: 'allow' })))

    await choose('Do it')
    expect(text()).toContain('Requests that wait for you already still need your answer.')
    await save()

    expect(setRule).toHaveBeenCalledWith('c-sample', {
      tool_key: 'buy',
      rule: 'allow',
      limit_amount_minor: 500000,
      limit_day_minor: null,
      limit_quantities: { wax: '20' },
    })
    expect(text()).toContain('Saved. This counts from now on.')
    expect(getRules).toHaveBeenCalledTimes(2)
  })

  it('says that "never" closes waiting requests, and drops the limit', async () => {
    await show(rules(rule()))
    setRule.mockResolvedValue(rule({ rule: 'refuse' }))

    await choose('Never do it')
    expect(text()).toContain('Requests for this that wait for you are closed when you save.')
    expect(wrapper.find('input').exists()).toBe(false)
    await save()

    expect(setRule.mock.calls[0][1]).toMatchObject({ rule: 'refuse', limit_amount_minor: null })
  })

  it('keeps the choice when saving fails', async () => {
    await show(rules())
    setRule.mockRejectedValue(new ApiError(0, 'network_error', 'Cannot be reached.'))

    await choose('Do it and tell me')
    await save()

    expect(text()).toContain('Cannot be reached.')
    expect(text()).not.toContain('Saved.')
    expect(button('Save').element.disabled).toBe(false)
  })

  it('names the rules for single employees', async () => {
    await show(
      rules(
        rule({ id: 'p2', applies_to: 'member', target: 'isha', rule: 'refuse' }),
        rule({ id: 'p3', applies_to: 'role', target: 'ceo', rule: 'ask' }),
      ),
    )
    expect(text()).toContain('Order supplies, Isha: Never do it')
    expect(text()).toContain('Order supplies, CEO: Ask me')
  })
})
