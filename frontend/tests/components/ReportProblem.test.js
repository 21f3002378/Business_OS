import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '@/api/client.js'
import { sendReport } from '@/api/report.js'
import ReportProblem from '@/components/frame/ReportProblem.vue'

vi.mock('@/api/report.js', () => ({ sendReport: vi.fn() }))
vi.mock('vue-router', () => ({ useRoute: () => ({ path: '/work' }) }))

let wrapper
beforeEach(() => {
  vi.resetAllMocks()
  wrapper = mount(ReportProblem, { global: { plugins: [PrimeVue] } })
})
afterEach(() => wrapper?.unmount())
const button = (label) => wrapper.findAll('button').find((b) => b.text() === label)

describe('report a problem', () => {
  it('sends the page and the words', async () => {
    sendReport.mockResolvedValue({ sent: true })
    await button('Report a problem').trigger('click')
    await wrapper.find('textarea').setValue('The button stays grey')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(sendReport).toHaveBeenCalledWith('/work', 'The button stays grey')
    expect(wrapper.text()).toContain('Thank you')
  })

  it('does not send nothing', async () => {
    await button('Report a problem').trigger('click')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(sendReport).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('Write a few words')
  })

  it('shows what the server says', async () => {
    sendReport.mockRejectedValue(new ApiError(429, 'too_many_reports', 'Please try tomorrow.'))
    await button('Report a problem').trigger('click')
    await wrapper.find('textarea').setValue('x')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(wrapper.text()).toContain('Please try tomorrow.')
  })
})
