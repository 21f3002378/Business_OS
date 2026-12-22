import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { changePriceItem, getPriceList } from '@/api/clientWork.js'
import PriceCheck from '@/components/results/PriceCheck.vue'
import { useSessionStore } from '@/stores/session.js'

import { ME } from '../helpers.js'

vi.mock('@/api/clientWork.js', () => ({ getPriceList: vi.fn(), changePriceItem: vi.fn() }))

const card = (more) => ({
  price_item_id: 'p1',
  service: 'Logo',
  unit: 'each',
  price_minor: 800000,
  jobs: 5,
  average_price_minor: 800000,
  rounds: 2,
  days: 4,
  hours: 10,
  an_hour_minor: 40000,
  verdict: 'raise',
  proposed_minor: 900000,
  sentences: ['Logo earns less an hour than your other work.'],
  plain: false,
  ...more,
})

const RESULT = (cards) => ({ average_an_hour_minor: 60000, cards })

beforeEach(() => {
  vi.resetAllMocks()
  sessionStorage.clear()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = ME.user
  session.memberships = ME.memberships
  getPriceList.mockResolvedValue({ currency: 'INR', items: [{ id: 'p1', price_minor: 800000 }] })
})

const show = async (cards) => {
  const wrapper = mount(PriceCheck, {
    props: { result: RESULT(cards) },
    global: { plugins: [PrimeVue] },
  })
  await flushPromises()
  return wrapper
}

describe('PriceCheck', () => {
  it('has the button only for a raise', async () => {
    const wrapper = await show([
      card(),
      card({ price_item_id: 'p2', service: 'Poster', verdict: 'keep' }),
      card({ price_item_id: 'p3', service: 'Flyer', verdict: 'not_enough' }),
    ])
    const buttons = wrapper.findAll('button')
    expect(buttons).toHaveLength(1)
    expect(buttons[0].text()).toBe('Change the price to ₹9,000')
    expect(wrapper.text()).toContain('Not enough work to say')
  })

  it('changes the price only on the press, then says so', async () => {
    changePriceItem.mockResolvedValue({})
    const wrapper = await show([card()])
    expect(changePriceItem).not.toHaveBeenCalled()
    await wrapper.find('button').trigger('click')
    await flushPromises()
    expect(changePriceItem).toHaveBeenCalledWith('c-sample', 'p1', { price_minor: 900000 })
    expect(wrapper.text()).toContain('Changed to ₹9,000.')
    expect(wrapper.find('button').exists()).toBe(false)
  })

  it('knows a price that was changed before', async () => {
    getPriceList.mockResolvedValue({ currency: 'INR', items: [{ id: 'p1', price_minor: 900000 }] })
    const wrapper = await show([card()])
    expect(wrapper.text()).toContain('Changed to ₹9,000.')
  })
})
