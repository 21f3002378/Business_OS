import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import Select from 'primevue/select'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '@/api/client.js'
import * as api from '@/api/social.js'
import SocialSettings from '@/components/social/SocialSettings.vue'
import { useSocialStore } from '@/stores/social.js'

import { CHOICES, MATERIAL, SETTINGS } from '../../social.js'

vi.mock('@/api/social.js', () => ({
  getSettings: vi.fn(),
  saveSettings: vi.fn(),
  getMaterial: vi.fn(),
}))

async function open(settings = null) {
  setActivePinia(createPinia())
  api.getSettings.mockResolvedValue({ settings, choices: CHOICES })
  await useSocialStore().load('c1')
  const wrapper = mount(SocialSettings, { global: { plugins: [PrimeVue] } })
  await flushPromises()
  return wrapper
}

const save = async (wrapper) => {
  await wrapper.find('form').trigger('submit')
  await flushPromises()
}

beforeEach(() => {
  vi.resetAllMocks()
  api.saveSettings.mockImplementation(async (_, values) => ({ settings: values, choices: CHOICES }))
})

describe('SocialSettings', () => {
  it('asks where you post first, and saves the ticks with their posts a month', async () => {
    const wrapper = await open()
    expect(wrapper.text()).toContain('YouTube')
    expect(wrapper.text()).toContain('Usually Wed, Sat at 18:00')
    await save(wrapper)
    expect(api.saveSettings).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('Tick at least one place where you post.')

    await wrapper.find('#' + wrapper.find('input[type=checkbox]').attributes('id')).setValue(true)
    expect(wrapper.find('input[aria-label="Posts a month on YouTube"]').exists()).toBe(true)
    await wrapper.find('input[aria-label="A new hashtag"]').setValue('handmade')
    await wrapper.find('input[aria-label="A new hashtag"]').trigger('keydown', { key: 'Enter' })
    await wrapper.find('input[aria-label="Your contact line"]').setValue('  Message us  ')
    await save(wrapper)

    expect(api.saveSettings).toHaveBeenCalledWith('c1', {
      platforms: { youtube: 4 },
      goal: 'new_clients',
      goal_item_id: null,
      tags: ['#handmade'],
      contact_line: 'Message us',
    })
    expect(wrapper.emitted('saved')).toEqual([[{ first: true }]])
    expect(wrapper.text()).toContain('Saved.')
  })

  it('fills in what was saved, and a second Save is not the first', async () => {
    const wrapper = await open(SETTINGS)
    expect(wrapper.find('input[aria-label="Posts a month on Instagram"]').element.value).toBe('4')
    expect(wrapper.find('input[aria-label="Posts a month on LinkedIn"]').exists()).toBe(false)
    expect(wrapper.text()).toContain('#editing')
    await wrapper.find('button[aria-label="Take away #editing"]').trigger('click')
    await save(wrapper)
    expect(api.saveSettings.mock.calls[0][1].tags).toEqual(['#studio'])
    expect(api.saveSettings.mock.calls[0][1].platforms).toEqual({ youtube: 2, instagram: 4 })
    expect(wrapper.emitted('saved')).toEqual([[{ first: false }]])
  })

  it('refuses a wrong hashtag, the same one twice and more than the most', async () => {
    const wrapper = await open({ ...SETTINGS, tags: [] })
    const input = wrapper.find('input[aria-label="A new hashtag"]')
    const add = async (text) => {
      await input.setValue(text)
      await input.trigger('keydown', { key: 'Enter' })
    }
    await add('#a')
    expect(wrapper.text()).toContain('A hashtag is # and 2 to 30 letters or numbers')
    await add('#हस्तनिर्मित')
    await add('#हस्तनिर्मित')
    expect(wrapper.text()).toContain('This hashtag is in the list already.')
    for (let at = 2; at <= 15; at += 1) await add(`#tag${at}`)
    expect(wrapper.findAll('.tags li')).toHaveLength(15)
    expect(input.attributes('disabled')).toBeDefined()
  })

  it('shows the problems the server found next to their field', async () => {
    api.saveSettings.mockRejectedValue(
      new ApiError(422, 'validation_failed', 'Leave out the number.', [
        { field: 'contact_line', message: 'Leave out the number: only a phone number may stand.' },
      ]),
    )
    const wrapper = await open(SETTINGS)
    await save(wrapper)
    expect(wrapper.text()).toContain('Leave out the number: only a phone number may stand.')
    expect(wrapper.emitted('saved')).toBeUndefined()
  })

  it('asks which product when the goal is to sell more of one', async () => {
    api.getMaterial.mockResolvedValue(MATERIAL)
    const wrapper = await open(SETTINGS)
    wrapper.findAllComponents(Select)[0].vm.$emit('update:modelValue', 'sell_product')
    await flushPromises()
    expect(api.getMaterial).toHaveBeenCalledWith('c1')
    const product = wrapper.findAllComponents(Select)[1]
    expect(product.exists()).toBe(true)
    product.vm.$emit('update:modelValue', 'i1')
    await save(wrapper)
    expect(api.saveSettings.mock.calls[0][1]).toMatchObject({
      goal: 'sell_product',
      goal_item_id: 'i1',
    })
  })
})
