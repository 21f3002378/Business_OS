import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ApiError } from '@/api/client.js'
import * as api from '@/api/social.js'
import { useSessionStore } from '@/stores/session.js'
import SocialView from '@/views/SocialView.vue'

import { ME } from '../helpers.js'
import {
  CHOICES,
  MATERIAL,
  NUMBERS,
  SETTINGS,
  monthOf,
  packPost,
  plan,
  weekOf,
} from '../social.js'

vi.mock('@/api/social.js', () => ({
  getSettings: vi.fn(),
  saveSettings: vi.fn(),
  getMaterial: vi.fn(),
  setMayPost: vi.fn(),
  setAbout: vi.fn(),
  startPlan: vi.fn(),
  getPlans: vi.fn(),
  acceptPlan: vi.fn(),
  getCalendar: vi.fn(),
  getWeek: vi.fn(),
  startWeek: vi.fn(),
  getNumbers: vi.fn(),
  packUrl: () => '/pack.zip',
}))

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = ME.user
  session.memberships = [{ ...ME.memberships[0], packs: ['social'] }]
  api.getMaterial.mockResolvedValue(MATERIAL)
  api.getPlans.mockResolvedValue(monthOf([plan()]))
  api.getCalendar.mockResolvedValue({ month: '2027-01', posts: [packPost()] })
  // The week of the day the test runs
  api.getWeek.mockImplementation(async (_, monday) => weekOf([packPost()], { monday }))
  api.getNumbers.mockResolvedValue(NUMBERS)
})

async function open(path = '/social') {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/social', name: 'social', component: SocialView }],
  })
  await router.push(path)
  const wrapper = mount(SocialView, { global: { plugins: [PrimeVue, router] } })
  await flushPromises()
  return { wrapper, router }
}

const tabs = (wrapper) => wrapper.findAll('[role=tab]').map((each) => each.text())
const selected = (wrapper) => wrapper.find('[role=tab][aria-selected=true]').text()

describe('SocialView', () => {
  it('shows Settings first while nothing is set, then goes to what Zoya may use', async () => {
    api.getSettings.mockResolvedValue({ settings: null, choices: CHOICES })
    api.saveSettings.mockResolvedValue({ settings: SETTINGS, choices: CHOICES })
    const { wrapper, router } = await open()
    expect(tabs(wrapper)[0]).toBe('Settings')
    expect(selected(wrapper)).toBe('Settings')
    expect(wrapper.find('form.social-settings').exists()).toBe(true)

    await wrapper.find('input[type=checkbox]').setValue(true)
    await wrapper.find('form.social-settings').trigger('submit')
    await flushPromises()
    expect(router.currentRoute.value.query.tab).toBe('material')
    expect(selected(wrapper)).toBe('What Zoya may use')
    expect(wrapper.text()).toContain('Your finished work')
  })

  it("opens this week's pack when everything is set, with Settings last", async () => {
    api.getSettings.mockResolvedValue({ settings: SETTINGS, choices: CHOICES })
    const { wrapper } = await open()
    expect(tabs(wrapper)).toEqual([
      'This week',
      'Plan',
      'Calendar',
      'What Zoya may use',
      'Numbers',
      'Settings',
    ])
    expect(selected(wrapper)).toBe('This week')
    expect(wrapper.text()).toContain('Download all')
  })

  it('opens the tab of the address, and a press on a tab changes it', async () => {
    api.getSettings.mockResolvedValue({ settings: SETTINGS, choices: CHOICES })
    const { wrapper, router } = await open('/social?tab=calendar')
    expect(selected(wrapper)).toBe('Calendar')
    expect(wrapper.find('table.grid').exists()).toBe(true)

    await wrapper.findAll('[role=tab]').find((each) => each.text() === 'Plan').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query.tab).toBe('plan')
  })

  it('opens Numbers, and the first tab for an unknown one', async () => {
    api.getSettings.mockResolvedValue({ settings: SETTINGS, choices: CHOICES })
    let { wrapper } = await open('/social?tab=numbers')
    expect(selected(wrapper)).toBe('Numbers')
    expect(wrapper.text()).toContain('Add an export')

    setActivePinia(createPinia())
    const session = useSessionStore()
    session.user = ME.user
    session.memberships = [{ ...ME.memberships[0], packs: ['social'] }]
    ;({ wrapper } = await open('/social?tab=nothing'))
    expect(selected(wrapper)).toBe('This week')
  })

  it('goes from an empty week to the plan', async () => {
    api.getSettings.mockResolvedValue({ settings: SETTINGS, choices: CHOICES })
    api.getWeek.mockImplementation(async (_, monday) => weekOf([], { monday }))
    const { wrapper, router } = await open()
    await wrapper.findAll('button').find((each) => each.text() === 'Open the plan').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query.tab).toBe('plan')
    expect(selected(wrapper)).toBe('Plan')
  })

  it('says what went wrong and tries again', async () => {
    api.getSettings
      .mockRejectedValueOnce(new ApiError(0, 'network_error', 'BusinessOS cannot be reached.'))
      .mockResolvedValue({ settings: SETTINGS, choices: CHOICES })
    const { wrapper } = await open()
    expect(wrapper.text()).toContain('BusinessOS cannot be reached.')
    await wrapper.findAll('button').find((each) => each.text() === 'Try again').trigger('click')
    await flushPromises()
    expect(selected(wrapper)).toBe('This week')
  })

  it('asks nothing for a staff login', async () => {
    useSessionStore().memberships = [{ ...ME.memberships[0], role: 'staff', packs: ['social'] }]
    await open()
    expect(api.getSettings).not.toHaveBeenCalled()
  })
})
