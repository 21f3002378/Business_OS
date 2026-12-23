import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '@/api/client.js'
import * as api from '@/api/social.js'
import MonthPlan from '@/components/social/MonthPlan.vue'
import { useSocialStore } from '@/stores/social.js'

import { CHOICES, SETTINGS, monthOf, plan, post } from '../../social.js'

vi.mock('@/api/social.js', () => ({
  getSettings: vi.fn(),
  saveSettings: vi.fn(),
  getMaterial: vi.fn(),
  setMayPost: vi.fn(),
  setAbout: vi.fn(),
  startPlan: vi.fn(),
  getPlans: vi.fn(),
  acceptPlan: vi.fn(),
}))

beforeEach(async () => {
  vi.resetAllMocks()
  vi.useFakeTimers({ shouldAdvanceTime: true })
  setActivePinia(createPinia())
  api.getSettings.mockResolvedValue({ settings: SETTINGS, choices: CHOICES })
  await useSocialStore().load('c1')
})
afterEach(() => vi.useRealTimers())

async function open() {
  const wrapper = mount(MonthPlan, { global: { plugins: [PrimeVue] } })
  await flushPromises()
  return wrapper
}

const press = (wrapper, label) => wrapper.findAll('button').find((each) => each.text() === label)

describe('MonthPlan', () => {
  it('shows the cards in date order with platform, day, material and reason', async () => {
    api.getPlans.mockResolvedValue(monthOf([plan()]))
    const wrapper = await open()
    const cards = wrapper.findAll('.card')
    expect(cards).toHaveLength(3)
    expect(cards[0].text()).toContain('Instagram')
    expect(cards[0].text()).toContain('12 Jan')
    expect(cards[0].text()).toContain(', 19:00')
    expect(cards[0].text()).toContain('From: Maths lesson in 10 minutes')
    expect(cards[0].text()).toContain('Why: Goal: get new clients for talks.')
    expect(cards[1].text()).toContain('YouTube')
    expect(cards[2].text()).toContain('New short clip from: Diet talk')
    expect(wrapper.find('.big').text()).toBe('3')
    expect(wrapper.findAll('video')).toHaveLength(3)
  })

  it('uses the ticked posts once, and says the clips are asked of the video team', async () => {
    api.getPlans.mockResolvedValue(monthOf([plan()]))
    const accepted = plan({ state: 'accepted', decided_at: '2026-12-26T05:00:00Z' }, [
      post({ state: 'planned' }),
      post({ id: 'p2', state: 'skipped' }),
      post({ id: 'p3', state: 'waiting_for_clip', new_clip: true }),
    ])
    let answer
    api.acceptPlan.mockReturnValue(new Promise((resolve) => (answer = resolve)))
    const wrapper = await open()
    // Untick the YouTube post (the second card by day)
    await wrapper.findAll('input[type=checkbox]')[1].setValue(false)
    expect(wrapper.text()).toContain('2 of 3 posts ticked.')

    await press(wrapper, 'Use this plan').trigger('click')
    await press(wrapper, 'Use this plan').trigger('click')
    expect(api.acceptPlan).toHaveBeenCalledTimes(1)
    expect(api.acceptPlan).toHaveBeenCalledWith('c1', 'plan1', ['p1', 'p3'])
    answer(accepted)
    await flushPromises()
    expect(wrapper.text()).toContain('Using this plan: 2 posts. The video team is asked for 1 short clips.')
    expect(wrapper.find('input[type=checkbox]').exists()).toBe(false)
    expect(wrapper.text()).toContain('In use since')
    expect(press(wrapper, 'Plan the month again')).toBeTruthy()
  })

  it('gives the reason while nothing is ticked', async () => {
    api.getPlans.mockResolvedValue(monthOf([plan({}, [post()])]))
    const wrapper = await open()
    await wrapper.find('input[type=checkbox]').setValue(false)
    const button = wrapper.find('button[aria-describedby]')
    expect(button.attributes('disabled')).toBeDefined()
    expect(wrapper.text()).toContain('Tick at least one post to use this plan.')
    expect(api.acceptPlan).not.toHaveBeenCalled()
  })

  it('says when the plan was answered already, and reads it again', async () => {
    api.getPlans.mockResolvedValue(monthOf([plan()]))
    api.acceptPlan.mockRejectedValue(
      new ApiError(409, 'already_answered', 'This plan was answered already.'),
    )
    const wrapper = await open()
    await press(wrapper, 'Use this plan').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('This plan was answered already.')
    expect(api.getPlans).toHaveBeenCalledTimes(2)
  })

  it('plans the month, says Zoya is planning and shows the plan when it comes', async () => {
    api.getPlans
      .mockResolvedValueOnce(monthOf([]))
      .mockResolvedValueOnce(monthOf([], { planning: true, task_id: 't1' }))
      .mockResolvedValue(monthOf([plan()]))
    api.startPlan.mockResolvedValue({ task_id: 't1', started: true })
    const wrapper = await open()
    expect(wrapper.text()).toContain('No plan for January 2027 yet')

    await press(wrapper, 'Plan the month').trigger('click')
    await flushPromises()
    expect(api.startPlan).toHaveBeenCalledWith('c1', undefined)
    expect(wrapper.text()).toContain('Zoya is planning…')
    expect(press(wrapper, 'Plan the month').attributes('disabled')).toBeDefined()

    await vi.advanceTimersByTimeAsync(2100)
    await vi.advanceTimersByTimeAsync(2100)
    await flushPromises()
    expect(wrapper.text()).not.toContain('Zoya is planning…')
    expect(wrapper.findAll('.card')).toHaveLength(3)
  })

  it('stops asking after two minutes', async () => {
    api.getPlans.mockResolvedValue(monthOf([], { planning: true, task_id: 't1' }))
    const wrapper = await open()
    expect(wrapper.text()).toContain('Zoya is planning…')
    await vi.advanceTimersByTimeAsync(125000)
    await flushPromises()
    expect(wrapper.text()).toContain('Zoya is still planning. Look again in a minute.')
    const asked = api.getPlans.mock.calls.length
    await vi.advanceTimersByTimeAsync(10000)
    expect(api.getPlans.mock.calls.length).toBe(asked)
  })

  it('sends the owner to Settings while nothing is set', async () => {
    api.getPlans.mockResolvedValue(monthOf([]))
    api.startPlan.mockRejectedValue(
      new ApiError(409, 'no_settings', 'Choose where you post first.'),
    )
    const wrapper = await open()
    await press(wrapper, 'Plan the month').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('Choose where you post first.')
    expect(wrapper.emitted('go')).toEqual([['settings']])
  })

  it('says when the app planned by itself', async () => {
    api.getPlans.mockResolvedValue(monthOf([plan({ by_code: true })]))
    const wrapper = await open()
    expect(wrapper.text()).toContain("made by the app's own rules")
  })
})
