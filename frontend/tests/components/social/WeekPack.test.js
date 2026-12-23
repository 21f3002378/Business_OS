import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '@/api/client.js'
import * as api from '@/api/social.js'
import WeekPack from '@/components/social/WeekPack.vue'
import { useSocialStore } from '@/stores/social.js'

import { packPost, weekOf } from '../../social.js'

vi.mock('@/api/social.js', () => ({
  getWeek: vi.fn(),
  startWeek: vi.fn(),
  markPosted: vi.fn(),
  skipPost: vi.fn(),
  writeAgain: vi.fn(),
  setShowPrice: vi.fn(),
  packUrl: (companyId, monday) => `/api/v1/companies/${companyId}/social/weeks/${monday}/pack.zip`,
}))

beforeEach(() => {
  vi.resetAllMocks()
  // Wednesday 13 January 2027
  vi.useFakeTimers({ shouldAdvanceTime: true, now: new Date(2027, 0, 13, 10, 0) })
  setActivePinia(createPinia())
  useSocialStore().companyId = 'c1'
})
afterEach(() => vi.useRealTimers())

async function open() {
  const wrapper = mount(WeekPack, { global: { plugins: [PrimeVue] } })
  await flushPromises()
  return wrapper
}

const WAITS = packPost({
  id: 'p2',
  day: '2027-01-16',
  state: 'waiting_for_clip',
  state_label: 'Waits for the clip',
  new_clip: true,
  texts: {},
  files: [],
  note: 'Waits for the video team.',
})

describe('WeekPack', () => {
  it("shows this week's posts with Download all", async () => {
    api.getWeek.mockResolvedValue(weekOf([packPost(), WAITS]))
    const wrapper = await open()
    expect(api.getWeek).toHaveBeenCalledWith('c1', '2027-01-11')
    expect(wrapper.find('.big').text()).toBe('2')
    const download = wrapper.find('a[download][href$="pack.zip"]')
    expect(download.attributes('href')).toBe('/api/v1/companies/c1/social/weeks/2027-01-11/pack.zip')
    expect(download.text()).toBe('Download all')
    expect(wrapper.findAll('.post-card')).toHaveLength(2)
    expect(wrapper.findAll('button[aria-label^="Copy"]')).toHaveLength(2)
    expect(wrapper.text()).toContain('Waits for the video team.')
  })

  it('says to download the files one by one when the pack is too big', async () => {
    api.getWeek.mockResolvedValue(weekOf([packPost()], { too_big: true }))
    const wrapper = await open()
    expect(wrapper.find('a[href$="pack.zip"]').exists()).toBe(false)
    expect(wrapper.text()).toContain('Download the files one by one.')
  })

  it('shows next week, and the earlier posts not marked as posted', async () => {
    api.getWeek.mockResolvedValue(
      weekOf([], { earlier: [packPost({ id: 'old', day: '2027-01-05' })] }),
    )
    const wrapper = await open()
    expect(wrapper.text()).toContain('No posts this week.')
    expect(wrapper.text()).toContain('Earlier, not marked as posted')

    api.getWeek.mockResolvedValue(weekOf([packPost()], { monday: '2027-01-18', sunday: '2027-01-24' }))
    await wrapper.findAll('[aria-pressed]').find((each) => each.text() === 'Next week').trigger('click')
    await flushPromises()
    expect(api.getWeek).toHaveBeenLastCalledWith('c1', '2027-01-18')
    expect(wrapper.find('.big').text()).toBe('1')
  })

  it('opens the plan when the week has no posts', async () => {
    api.getWeek.mockResolvedValue(weekOf([]))
    const wrapper = await open()
    await wrapper.findAll('button').find((each) => each.text() === 'Open the plan').trigger('click')
    expect(wrapper.emitted('go')).toEqual([['plan']])
  })

  it("makes this week's pack and asks again while Nikhil writes", async () => {
    const planned = packPost({ state: 'planned', state_label: 'Planned', texts: {} })
    api.getWeek
      .mockResolvedValueOnce(weekOf([planned]))
      .mockResolvedValueOnce(weekOf([{ ...planned, writing: true }]))
      .mockResolvedValueOnce(weekOf([{ ...planned, writing: true }]))
      .mockResolvedValue(weekOf([packPost()]))
    api.startWeek.mockResolvedValue({ task_id: 't1', started: true })
    const wrapper = await open()
    await wrapper.findAll('button').find((each) => each.text() === "Make this week's pack").trigger('click')
    await flushPromises()
    expect(api.startWeek).toHaveBeenCalledWith('c1')
    expect(wrapper.text()).toContain('Nikhil is asked for the texts of the week.')
    expect(wrapper.text()).toContain('Nikhil is writing the texts…')

    await vi.advanceTimersByTimeAsync(3100)
    await vi.advanceTimersByTimeAsync(3100)
    await flushPromises()
    expect(wrapper.text()).toContain('Fractions made easy in one minute.')
    const asked = api.getWeek.mock.calls.length
    await vi.advanceTimersByTimeAsync(10000)
    expect(api.getWeek.mock.calls.length).toBe(asked)
  })

  it('says what went wrong with the week', async () => {
    api.getWeek.mockRejectedValue(new ApiError(0, 'network_error', 'BusinessOS cannot be reached.'))
    const wrapper = await open()
    expect(wrapper.text()).toContain('BusinessOS cannot be reached.')
  })
})
