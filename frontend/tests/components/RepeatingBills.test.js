import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import InputNumber from 'primevue/inputnumber'
import { describe, expect, it, vi } from 'vitest'

import * as api from '@/api/clientWork.js'
import RepeatingBills from '@/components/clients/RepeatingBills.vue'

vi.mock('@/api/clientWork.js', () => ({
  listRepeatingBills: vi.fn(),
  changeRepeatingBill: vi.fn(),
  addRepeatingBill: vi.fn(),
  listCustomers: vi.fn(),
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
    const wrapper = mount(RepeatingBills, { props: { companyId: 'c1' }, global: { plugins: [PrimeVue] } })
    await flushPromises()
    expect(wrapper.text()).toContain('Asha: Care plan')
    await wrapper.findAll('button').find((b) => b.text() === 'Pause').trigger('click')
    await flushPromises()
    expect(api.changeRepeatingBill).toHaveBeenCalledWith('c1', 'b1', 'pause')
    expect(api.listRepeatingBills).toHaveBeenCalledTimes(2)
  })

  it('adds a monthly bill for a customer', async () => {
    api.listRepeatingBills.mockResolvedValue({ bills: [] })
    api.listCustomers.mockResolvedValue({ contacts: [{ id: 'k1', name: 'Asha' }] })
    api.addRepeatingBill.mockResolvedValue({})
    const wrapper = mount(RepeatingBills, { props: { companyId: 'c1' }, global: { plugins: [PrimeVue] } })
    await flushPromises()
    await wrapper.findAll('button').find((b) => b.text() === 'Add a monthly bill').trigger('click')
    await flushPromises()
    await wrapper.find('select').setValue('k1')
    await wrapper.find('input[placeholder="Monthly care"]').setValue('Care plan')
    wrapper.findAllComponents(InputNumber)[0].vm.$emit('update:modelValue', 1500)
    await flushPromises()
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(api.addRepeatingBill).toHaveBeenCalledWith('c1', {
      contact_id: 'k1',
      title: 'Care plan',
      amount_minor: 150000,
      day_of_month: 1,
    })
  })

  it('asks for what is missing and sends nothing', async () => {
    api.listRepeatingBills.mockResolvedValue({ bills: [] })
    api.listCustomers.mockResolvedValue({ contacts: [] })
    const wrapper = mount(RepeatingBills, { props: { companyId: 'c1' }, global: { plugins: [PrimeVue] } })
    await flushPromises()
    await wrapper.findAll('button').find((b) => b.text() === 'Add a monthly bill').trigger('click')
    await flushPromises()
    await wrapper.find('form').trigger('submit')
    expect(wrapper.text()).toContain('Choose the client')
    expect(api.addRepeatingBill).not.toHaveBeenCalled()
  })
})
