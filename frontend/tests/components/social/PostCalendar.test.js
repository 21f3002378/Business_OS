import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as api from '@/api/social.js'
import PostCalendar from '@/components/social/PostCalendar.vue'
import { useSocialStore } from '@/stores/social.js'

import { CHOICES, SETTINGS, monthOf, plan, post } from '../../social.js'

vi.mock('@/api/social.js', () => ({
  getSettings: vi.fn(),
  getPlans: vi.fn(),
}))

beforeEach(async () => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
  api.getSettings.mockResolvedValue({ settings: SETTINGS, choices: CHOICES })
  await useSocialStore().load('c1')
})

async function open() {
  const wrapper = mount(PostCalendar, { global: { plugins: [PrimeVue] } })
  await flushPromises()
  return wrapper
}

const accepted = () =>
  plan({ state: 'accepted' }, [
    post({ state: 'planned', state_label: 'Planned' }),
    post({ id: 'p2', day: '2027-01-14', state: 'skipped', state_label: 'Not used' }),
    post({
      id: 'p3',
      day: '2027-01-26',
      platform_name: 'YouTube',
      state: 'ready',
      state_label: 'Ready',
      texts: { Title: 'Fractions in one minute' },
    }),
  ])

describe('PostCalendar', () => {
  it('puts each post on its day in a month grid, without the skipped ones', async () => {
    api.getPlans.mockResolvedValue(monthOf([accepted()]))
    const wrapper = await open()
    const grid = wrapper.find('table.grid')
    expect(grid.findAll('thead th').map((each) => each.text())[0]).toBe('Mon')
    expect(grid.findAll('tbody tr')).toHaveLength(5)
    const cell = grid.findAll('td').find((each) => each.find('.number').exists() && each.find('.number').text() === '12')
    expect(cell.find('button').text()).toContain('Instagram')
    expect(cell.find('button').text()).toContain('Planned')
    expect(grid.findAll('button.post')).toHaveLength(2)
  })

  it('lists the weeks with posts for a phone', async () => {
    api.getPlans.mockResolvedValue(monthOf([accepted()]))
    const wrapper = await open()
    const weeks = wrapper.findAll('.weeks > li')
    expect(weeks).toHaveLength(2)
    expect(weeks[0].find('h3').text()).toContain('Week of')
    expect(weeks[0].find('h3').text()).toContain('11 Jan')
    expect(weeks[1].text()).toContain('YouTube')
  })

  it('opens a post with a press, and closes it again', async () => {
    api.getPlans.mockResolvedValue(monthOf([accepted()]))
    const wrapper = await open()
    const button = wrapper.findAll('table.grid button.post')[1]
    await button.trigger('click')
    expect(button.attributes('aria-expanded')).toBe('true')
    const opened = wrapper.find('.opened')
    expect(opened.text()).toContain('From: Maths lesson in 10 minutes')
    expect(opened.text()).toContain('Fractions in one minute')
    await button.trigger('click')
    expect(wrapper.find('.opened').exists()).toBe(false)
  })

  it('says when there is nothing to show, and when the posts are only proposed', async () => {
    api.getPlans.mockResolvedValueOnce(monthOf([]))
    let wrapper = await open()
    expect(wrapper.text()).toContain('No posts planned for January 2027.')
    expect(wrapper.find('table.grid').exists()).toBe(false)

    setActivePinia(createPinia())
    await useSocialStore().load('c1')
    api.getPlans.mockResolvedValue(monthOf([plan()]))
    wrapper = await open()
    expect(wrapper.text()).toContain('These posts are proposed.')
  })
})
