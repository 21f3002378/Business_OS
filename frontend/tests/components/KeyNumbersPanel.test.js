import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '@/api/client.js'
import { getOverview } from '@/api/overview.js'
import KeyNumbersPanel from '@/components/home/KeyNumbersPanel.vue'
import { useStreamStore } from '@/stores/live.js'

vi.mock('@/api/overview.js', () => ({ getOverview: vi.fn() }))
vi.mock('@/api/live.js', () => ({ getLive: vi.fn(), openStream: vi.fn() }))

const number = (key, unit, value, note = null) => ({ key, label: key, unit, value, note })

const OVERVIEW = {
  currency: 'INR',
  key_numbers: [
    number('Cash on hand', 'money', 42078665, '₹20,970 of it is held for customers'),
    number('Days of stock left', 'days', 9, 'Soy wax runs out first'),
    number('Orders this week', 'count', 31),
    number('Open tasks', 'count', 0),
    number('Unknown', 'days', null),
  ],
}

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
})

const mountPanel = () =>
  mount(KeyNumbersPanel, { props: { companyId: 'c-a' }, global: { plugins: [PrimeVue] } })

describe('KeyNumbersPanel', () => {
  it.each([
    [['written'], 2],
    [['task', 'approval'], 2],
    [[], 2],
    [['chat'], 1],
    [['talk'], 1],
  ])('after a live change of %j it has asked %i times', async (what, times) => {
    getOverview.mockResolvedValue(OVERVIEW)
    mountPanel()
    await flushPromises()

    useStreamStore().change = { what }
    await flushPromises()

    expect(getOverview).toHaveBeenCalledTimes(times)
  })

  it('shows the numbers of the API, each in its own unit', async () => {
    getOverview.mockResolvedValue(OVERVIEW)
    const wrapper = mountPanel()
    expect(wrapper.text()).toContain('Loading the numbers')

    await flushPromises()

    expect(wrapper.findAll('.stat-value').map((value) => value.text())).toEqual([
      '₹4,20,786.65',
      '9 days',
      '31',
      '0',
      'No data yet',
    ])
    expect(wrapper.text()).toContain('Soy wax runs out first')
  })

  it('explains an error and tries again', async () => {
    getOverview.mockRejectedValueOnce(new ApiError(500, 'server_error', 'Something went wrong.'))
    getOverview.mockResolvedValueOnce(OVERVIEW)
    const wrapper = mountPanel()
    await flushPromises()
    expect(wrapper.text()).toContain('Something went wrong.')

    await wrapper.find('button').trigger('click')
    await flushPromises()

    expect(wrapper.text()).not.toContain('Something went wrong.')
    expect(wrapper.findAll('.stat-value')).toHaveLength(5)
  })

  it('asks again when the owner switches company', async () => {
    getOverview.mockResolvedValue(OVERVIEW)
    const wrapper = mountPanel()
    await flushPromises()

    await wrapper.setProps({ companyId: 'c-b' })

    expect(getOverview).toHaveBeenLastCalledWith('c-b')
    expect(wrapper.text()).toContain('Loading the numbers')
  })

  it('says so when the template has no key numbers', async () => {
    getOverview.mockResolvedValue({ currency: 'INR', key_numbers: [] })
    const wrapper = mountPanel()
    await flushPromises()

    expect(wrapper.text()).toContain('There are no numbers for this kind of business yet.')
  })
})
