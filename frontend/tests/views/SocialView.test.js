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
import { CHOICES, MATERIAL, SETTINGS, monthOf, plan } from '../social.js'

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

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = ME.user
  session.memberships = [{ ...ME.memberships[0], packs: ['social'] }]
  api.getMaterial.mockResolvedValue(MATERIAL)
  api.getPlans.mockResolvedValue(monthOf([plan()]))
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

  it('opens the plan when everything is set, with Settings last', async () => {
    api.getSettings.mockResolvedValue({ settings: SETTINGS, choices: CHOICES })
    const { wrapper } = await open()
    expect(tabs(wrapper)).toEqual(['Plan', 'Calendar', 'What Zoya may use', 'Settings'])
    expect(selected(wrapper)).toBe('Plan')
    expect(wrapper.text()).toContain('Use this plan')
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

  it('shows no tab of the second pass yet', async () => {
    api.getSettings.mockResolvedValue({ settings: SETTINGS, choices: CHOICES })
    const { wrapper } = await open('/social?tab=week')
    expect(tabs(wrapper)).not.toContain('This week')
    expect(tabs(wrapper)).not.toContain('Numbers')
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
    expect(selected(wrapper)).toBe('Plan')
  })

  it('asks nothing for a staff login', async () => {
    useSessionStore().memberships = [{ ...ME.memberships[0], role: 'staff', packs: ['social'] }]
    await open()
    expect(api.getSettings).not.toHaveBeenCalled()
  })
})
