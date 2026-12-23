import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as api from '@/api/social.js'
import PostCalendar from '@/components/social/PostCalendar.vue'
import { useSocialStore } from '@/stores/social.js'

import { CHOICES, SETTINGS, packPost } from '../../social.js'

vi.mock('@/api/social.js', () => ({
  getSettings: vi.fn(),
  getPlans: vi.fn(),
  getCalendar: vi.fn(),
  markPosted: vi.fn(),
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

const month = (posts) => ({ month: '2027-01', posts })
const POSTS = [
  packPost({ state: 'planned', state_label: 'Planned', texts: {} }),
  packPost({ id: 'p2', day: '2027-01-14', state: 'skipped', state_label: 'Not used' }),
  packPost({
    id: 'p3',
    day: '2027-01-26',
    platform_name: 'YouTube',
    texts: { Title: 'Fractions in one minute' },
  }),
]

describe('PostCalendar', () => {
  it('asks for the month in use and puts each post on its day, without the skipped', async () => {
    api.getCalendar.mockResolvedValue(month(POSTS))
    const wrapper = await open()
    expect(api.getCalendar).toHaveBeenCalledWith('c1', undefined)
    const grid = wrapper.find('table.grid')
    expect(grid.findAll('thead th').map((each) => each.text())[0]).toBe('Mon')
    expect(grid.findAll('tbody tr')).toHaveLength(5)
    const cell = grid
      .findAll('td')
      .find((each) => each.find('.number').exists() && each.find('.number').text() === '12')
    expect(cell.find('button').text()).toContain('Instagram')
    expect(cell.find('button').text()).toContain('Planned')
    expect(grid.findAll('button.post')).toHaveLength(2)
  })

  it('lists the weeks with posts for a phone', async () => {
    api.getCalendar.mockResolvedValue(month(POSTS))
    const wrapper = await open()
    const weeks = wrapper.findAll('.weeks > li')
    expect(weeks).toHaveLength(2)
    expect(weeks[0].find('h3').text()).toContain('Week of')
    expect(weeks[0].find('h3').text()).toContain('11 Jan')
    expect(weeks[1].text()).toContain('YouTube')
  })

  it('opens a post with its texts and presses, and closes it again', async () => {
    api.getCalendar.mockResolvedValue(month(POSTS))
    api.markPosted.mockResolvedValue({ ...POSTS[2], state: 'posted', state_label: 'Posted' })
    const wrapper = await open()
    const button = wrapper.findAll('table.grid button.post')[1]
    await button.trigger('click')
    expect(button.attributes('aria-expanded')).toBe('true')
    const opened = wrapper.find('.opened')
    expect(opened.text()).toContain('Fractions in one minute')

    // A press in the opened post changes the calendar too
    await opened.findAll('button').find((each) => each.text() === 'I posted it').trigger('click')
    await wrapper.find('form.mark').trigger('submit')
    await flushPromises()
    expect(button.text()).toContain('Posted')

    await wrapper.findAll('button').find((each) => each.text() === 'Close').trigger('click')
    expect(wrapper.find('.opened').exists()).toBe(false)
  })

  it('says when no post is planned', async () => {
    api.getCalendar.mockResolvedValue(month([]))
    const wrapper = await open()
    expect(wrapper.text()).toContain('No posts planned for January 2027.')
    expect(wrapper.find('table.grid').exists()).toBe(false)
  })

  it('asks for the next month when it is picked', async () => {
    api.getCalendar.mockResolvedValueOnce(month(POSTS))
    api.getPlans.mockResolvedValue({ month: '2027-02', plans: [], planning: false, task_id: null })
    api.getCalendar.mockResolvedValueOnce({ month: '2027-02', posts: [] })
    const social = useSocialStore()
    social.thisMonth = '2027-01'
    const wrapper = await open()
    await wrapper.findAll('[aria-pressed]').find((each) => each.text() === 'February 2027').trigger('click')
    await flushPromises()
    expect(api.getCalendar).toHaveBeenLastCalledWith('c1', '2027-02')
    expect(wrapper.text()).toContain('No posts planned for February 2027.')
  })
})
