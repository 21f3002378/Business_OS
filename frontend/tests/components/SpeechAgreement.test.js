import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { getMe } from '@/api/auth.js'
import { getSpeechAgreement, setSpeechAgreement } from '@/api/agreement.js'
import SpeechAgreement from '@/components/control/SpeechAgreement.vue'
import { useSessionStore } from '@/stores/session.js'

import { ME } from '../helpers.js'

vi.mock('@/api/auth.js', () => ({ getMe: vi.fn() }))
vi.mock('@/api/agreement.js', () => ({
  getSpeechAgreement: vi.fn(),
  setSpeechAgreement: vi.fn(),
}))

const TEXT = 'Your browser sends the sound to Google or Apple.'
let wrapper
const button = (label) => wrapper.findAll('button').find((b) => b.text() === label)

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
  setActivePinia(createPinia())
  getMe.mockResolvedValue(ME)
})
afterEach(() => wrapper?.unmount())

const show = async () => {
  await useSessionStore().load()
  wrapper = mount(SpeechAgreement, {
    props: { companyId: 'c-real' },
    global: { plugins: [PrimeVue] },
  })
  await flushPromises()
}

describe('speaking in a real company', () => {
  it('says where the sound goes and starts off', async () => {
    getSpeechAgreement.mockResolvedValue({ needed: true, agreed: false, version: 1, text: TEXT })
    await show()
    expect(wrapper.text()).toContain(TEXT)
    expect(wrapper.text()).toContain('Off.')
  })

  it('sends the version that was read, and reloads the list of companies', async () => {
    getSpeechAgreement.mockResolvedValue({ needed: true, agreed: false, version: 1, text: TEXT })
    setSpeechAgreement.mockResolvedValue({ needed: true, agreed: true, version: 1, text: TEXT })
    await show()
    getMe.mockClear()
    await button('I agree: switch speaking on').trigger('click')
    await flushPromises()
    expect(setSpeechAgreement).toHaveBeenCalledWith('c-real', { agreed: true, version: 1 })
    expect(getMe).toHaveBeenCalled()
    expect(wrapper.text()).toContain('On.')
  })

  it('can be taken back', async () => {
    getSpeechAgreement.mockResolvedValue({ needed: true, agreed: true, version: 1, text: TEXT })
    setSpeechAgreement.mockResolvedValue({ needed: true, agreed: false, version: 1, text: TEXT })
    await show()
    await button('Take it back').trigger('click')
    await flushPromises()
    expect(setSpeechAgreement).toHaveBeenCalledWith('c-real', { agreed: false, version: 1 })
    expect(wrapper.text()).toContain('Off.')
  })
})
