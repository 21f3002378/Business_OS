import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '@/api/client.js'
import { uploadFile } from '@/api/media.js'
import * as api from '@/api/social.js'
import MaterialList from '@/components/social/MaterialList.vue'
import { useSocialStore } from '@/stores/social.js'

import { CHOICES, MATERIAL, SETTINGS } from '../../social.js'

vi.mock('@/api/social.js', () => ({
  getSettings: vi.fn(),
  getMaterial: vi.fn(),
  setMayPost: vi.fn(),
  setAbout: vi.fn(),
}))
vi.mock('@/api/media.js', () => ({
  uploadFile: vi.fn(),
  contentUrl: (companyId, fileId) => `/api/v1/companies/${companyId}/media/files/${fileId}/content`,
}))

beforeEach(async () => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
  api.getSettings.mockResolvedValue({ settings: SETTINGS, choices: CHOICES })
  api.getMaterial.mockResolvedValue(MATERIAL)
  await useSocialStore().load('c1')
})

async function open() {
  const wrapper = mount(MaterialList, { global: { plugins: [PrimeVue] } })
  await flushPromises()
  return wrapper
}

const switchOf = (wrapper, title) => wrapper.find(`input[aria-label="May be posted: ${title}"]`)

describe('MaterialList', () => {
  it('lists finished work with its switch, clips and products', async () => {
    const wrapper = await open()
    expect(wrapper.text()).toContain('Your finished work')
    expect(wrapper.text()).toContain('Short clips')
    expect(wrapper.text()).toContain('Your products')
    expect(switchOf(wrapper, 'Maths lesson in 10 minutes').element.checked).toBe(false)
    expect(switchOf(wrapper, 'Our studio tour').element.checked).toBe(true)
    // A client's work that is off asks for the client's OK first
    expect(wrapper.findAll('.hint')[0].text()).toBe('Ask your client first.')
    expect(wrapper.text()).toContain('Delivered as a link')
    expect(wrapper.text()).toContain('Add a photo so Zoya can post it.')
  })

  it('switches May be posted with the owner press', async () => {
    api.setMayPost.mockResolvedValue({ enquiry_id: 'o1', value: true })
    const wrapper = await open()
    await switchOf(wrapper, 'Maths lesson in 10 minutes').setValue(true)
    await flushPromises()
    expect(api.setMayPost).toHaveBeenCalledWith('c1', 'o1', true)
    expect(switchOf(wrapper, 'Maths lesson in 10 minutes').element.checked).toBe(true)
    expect(wrapper.text()).not.toContain('Ask your client first.')
  })

  it('says when the switch could not be changed', async () => {
    api.setMayPost.mockRejectedValue(new ApiError(404, 'not_found', 'We could not find that work.'))
    const wrapper = await open()
    await switchOf(wrapper, 'Maths lesson in 10 minutes').setValue(true)
    await flushPromises()
    expect(wrapper.text()).toContain('We could not find that work.')
  })

  it('adds photos to a product through the upload in parts', async () => {
    uploadFile.mockResolvedValue({ id: 'm1' })
    const wrapper = await open()
    const input = wrapper.find('input[aria-label="Add photos: Rose jar"]')
    const photo = new File(['x'], 'jar.jpg', { type: 'image/jpeg' })
    Object.defineProperty(input.element, 'files', { value: [photo] })
    await input.trigger('change')
    await flushPromises()
    expect(uploadFile).toHaveBeenCalledWith('c1', photo, {
      ownerType: 'item',
      ownerId: 'i1',
      role: 'main',
    })
    expect(api.getMaterial).toHaveBeenCalledTimes(2)
    expect(wrapper.text()).toContain('Photos added.')
  })

  it('keeps "About this product"', async () => {
    api.setAbout.mockResolvedValue({ item_id: 'i1', about: 'Hand-poured in small batches.' })
    const wrapper = await open()
    await wrapper.find('input[aria-label="About this product: Rose jar"]').setValue('Hand-poured in small batches. ')
    await wrapper.find('form.about-line').trigger('submit')
    await flushPromises()
    expect(api.setAbout).toHaveBeenCalledWith('c1', 'i1', 'Hand-poured in small batches.')
    expect(wrapper.text()).toContain('Saved.')
  })

  it('says what appears here while there is nothing', async () => {
    api.getMaterial.mockResolvedValue({ work: [], clips: [], products: [] })
    const wrapper = await open()
    expect(wrapper.text()).toContain('Nothing to post from yet.')
  })
})
