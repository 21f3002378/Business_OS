import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '@/api/client.js'
import { deleteEverything } from '@/api/companies.js'
import MyData from '@/components/control/MyData.vue'

const push = vi.hoisted(() => vi.fn())
vi.mock('vue-router', () => ({ useRouter: () => ({ push }) }))
vi.mock('@/api/auth.js', () => ({ getMe: vi.fn().mockResolvedValue({}) }))
vi.mock('@/api/companies.js', () => ({
  deleteEverything: vi.fn(),
  exportUrl: (id) => `/api/v1/companies/${id}/export`,
}))

let wrapper
beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
  wrapper = mount(MyData, {
    props: { companyId: 'c1', name: 'Candle Co' },
    global: { plugins: [PrimeVue] },
  })
})
afterEach(() => wrapper?.unmount())
const button = (label) => wrapper.findAll('button').find((b) => b.text() === label)

describe('what happens with my data', () => {
  it('offers the download', () => {
    expect(wrapper.find('a.download').attributes('href')).toBe('/api/v1/companies/c1/export')
  })

  it('does not delete until the exact name is typed', async () => {
    await button('Delete all my data').trigger('click')
    expect(button('Delete everything').attributes('disabled')).toBeDefined()
    await wrapper.find('input').setValue('candle')
    expect(button('Delete everything').attributes('disabled')).toBeDefined()
    await wrapper.find('input').setValue('Candle Co')
    expect(button('Delete everything').attributes('disabled')).toBeUndefined()
  })

  it('sends the name and goes home', async () => {
    deleteEverything.mockResolvedValue({ deleted: true, rows: 3 })
    await button('Delete all my data').trigger('click')
    await wrapper.find('input').setValue('Candle Co')
    await button('Delete everything').trigger('click')
    await flushPromises()
    expect(deleteEverything).toHaveBeenCalledWith('c1', 'Candle Co')
    expect(push).toHaveBeenCalledWith({ name: 'home' })
  })

  it('shows the answer when it fails', async () => {
    deleteEverything.mockRejectedValue(new ApiError(422, 'x', 'Name does not match.'))
    await button('Delete all my data').trigger('click')
    await wrapper.find('input').setValue('Candle Co')
    await button('Delete everything').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('Name does not match.')
  })
})
