import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { getAttendance, setAttendance } from '@/api/people.js'
import AttendanceToday from '@/components/people/AttendanceToday.vue'

vi.mock('@/api/people.js', () => ({ getAttendance: vi.fn(), setAttendance: vi.fn() }))

const day = (people) => ({ day: '2026-12-16', me: 'm', people })
const person = (id, name, kind = null) => ({
  member_id: id,
  name,
  title: 'Developer',
  kind,
  note: '',
  may_set: true,
})

let wrapper
beforeEach(() => vi.resetAllMocks())
afterEach(() => wrapper?.unmount())

async function show() {
  wrapper = mount(AttendanceToday, { props: { companyId: 'c' }, global: { plugins: [PrimeVue] } })
  await flushPromises()
}
const buttons = (group) => wrapper.get(`[aria-label="${group}"]`).findAll('button')

describe('AttendanceToday', () => {
  it('sets my own day with one button', async () => {
    getAttendance.mockResolvedValue(day([person('m', 'Me')]))
    setAttendance.mockResolvedValue(day([person('m', 'Me', 'present')]))
    await show()

    await buttons('Your day')[0].trigger('click')
    await flushPromises()

    expect(setAttendance).toHaveBeenCalledWith('c', 'm', 'present')
    expect(buttons('Your day')[0].attributes('aria-pressed')).toBe('true')
  })

  it('lets the one above set the day of a person below', async () => {
    getAttendance.mockResolvedValue(day([person('m', 'Me'), person('d', 'Dev')]))
    setAttendance.mockResolvedValue(day([person('m', 'Me'), person('d', 'Dev', 'leave')]))
    await show()

    await buttons('Day of Dev')[3].trigger('click')
    await flushPromises()

    expect(setAttendance).toHaveBeenCalledWith('c', 'd', 'leave')
  })

  it('shows nothing when there is nobody to set a day for', async () => {
    getAttendance.mockResolvedValue(day([]))
    await show()

    expect(wrapper.text()).toBe('')
  })
})
