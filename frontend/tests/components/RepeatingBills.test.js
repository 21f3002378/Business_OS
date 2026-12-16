import { flushPromises, mount } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'

import * as api from '@/api/clientWork.js'
import RepeatingBills from '@/components/clients/RepeatingBills.vue'

vi.mock('@/api/clientWork.js', () => ({
  listRepeatingBills: vi.fn(),
  changeRepeatingBill: vi.fn(),
}))

const bill = {
  id: 'b1',
  client: 'Asha',
  title: 'Care plan',
  amount_minor: 500000,
  day_of_month: 5,
  ends_on: null,
  paused: false,
}

describe('RepeatingBills', () => {
  it('pauses a bill and loads again', async () => {
    api.listRepeatingBills.mockResolvedValue({ bills: [bill] })
    api.changeRepeatingBill.mockResolvedValue({})
    const wrapper = mount(RepeatingBills, { props: { companyId: 'c1' } })
    await flushPromises()
    expect(wrapper.text()).toContain('Asha: Care plan')
    await wrapper.findAll('button').find((b) => b.text() === 'Pause').trigger('click')
    await flushPromises()
    expect(api.changeRepeatingBill).toHaveBeenCalledWith('c1', 'b1', 'pause')
    expect(api.listRepeatingBills).toHaveBeenCalledTimes(2)
  })

  it('shows nothing when there are none', async () => {
    api.listRepeatingBills.mockResolvedValue({ bills: [] })
    const wrapper = mount(RepeatingBills, { props: { companyId: 'c1' } })
    await flushPromises()
    expect(wrapper.find('section').exists()).toBe(false)
  })
})
