import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { checkConsent, listConsents, withdrawConsent } from '@/api/voiceConsents.js'
import VoiceConsents from '@/components/clients/VoiceConsents.vue'
import { useSessionStore } from '@/stores/session.js'

vi.mock('@/api/media.js', () => ({ uploadFile: vi.fn() }))
vi.mock('@/api/voiceConsents.js', () => ({
  listConsents: vi.fn(),
  startConsent: vi.fn(),
  recordedConsent: vi.fn(),
  checkConsent: vi.fn(),
  withdrawConsent: vi.fn(),
  recordingUrl: (company, contact, id) => `/rec/${company}/${contact}/${id}`,
}))

const row = (more = {}) => ({
  id: 'k1',
  speaker_name: 'Asha',
  language: 'en',
  text: 'My name is Asha.',
  state: 'recorded',
  words_heard: 0.92,
  created_at: '2026-12-22T10:00:00Z',
  checked_at: null,
  withdrawn_at: null,
  withdrawn_why: null,
  has_recording: true,
  ...more,
})
const PAGE = {
  heard: 'I heard it: this is {speaker}, reading the sentence',
  words_heard: 'The recording says the sentence: {share}% of the words',
  no_microphone: 'Recording needs this page on this computer (localhost) or https.',
  withdraw_why: 'Why?',
}

async function open(rows, owner = true) {
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.memberships = [{ company_id: 'c1', company_name: 'Studio', role: owner ? 'owner' : 'staff' }]
  listConsents.mockResolvedValue({ consents: rows, page: PAGE })
  const view = mount(VoiceConsents, {
    props: { companyId: 'c1', contactId: 'p1' },
    global: { plugins: [PrimeVue] },
  })
  await flushPromises()
  return view
}

describe('VoiceConsents', () => {
  beforeEach(() => vi.clearAllMocks())

  it('lists the speaker with the state and the words heard', async () => {
    const view = await open([row()])
    expect(view.text()).toContain('Asha')
    expect(view.text()).toContain('Waiting for your check')
    expect(view.text()).toContain('The recording says the sentence: 92% of the words')
  })

  it('lets the owner press only after the whole recording was played', async () => {
    checkConsent.mockResolvedValue({ consents: [row({ state: 'valid' })] })
    const view = await open([row()])
    const press = view.findAll('button').find((each) => each.text().startsWith('I heard it'))
    expect(press.attributes('disabled')).toBeDefined()
    await view.find('audio').trigger('ended')
    expect(press.attributes('disabled')).toBeUndefined()
    await press.trigger('click')
    await flushPromises()
    expect(checkConsent).toHaveBeenCalledWith('c1', 'p1', 'k1')
    expect(view.text()).toContain('Valid')
  })

  it('shows no press and no withdraw to staff', async () => {
    const view = await open([row()], false)
    expect(view.text()).not.toContain('I heard it')
    expect(view.text()).not.toContain('Withdraw')
  })

  it('asks why before a withdrawal, then withdraws on the second press', async () => {
    withdrawConsent.mockResolvedValue({ consents: [row({ state: 'withdrawn', withdrawn_why: 'no more' })] })
    const view = await open([row({ state: 'valid' })])
    await view.findAll('button').find((each) => each.text() === 'Withdraw').trigger('click')
    expect(withdrawConsent).not.toHaveBeenCalled()
    await view.find('input[maxlength="200"]').setValue('no more')
    await view.findAll('button').find((each) => each.text() === 'Withdraw now').trigger('click')
    await flushPromises()
    expect(withdrawConsent).toHaveBeenCalledWith('c1', 'p1', 'k1', 'no more')
    expect(view.text()).toContain('Withdrawn')
  })

  it('offers no microphone on a page that is not secure, and says what to do', async () => {
    const view = await open([])
    await view.findAll('button').find((each) => each.text() === 'Record a consent').trigger('click')
    const { startConsent } = await import('@/api/voiceConsents.js')
    startConsent.mockResolvedValue({ text: 'My name is Asha.' })
    await view.find('input[aria-label="Speaker\'s name"]').setValue('Asha')
    await view.findAll('button').find((each) => each.text() === 'Show the sentence').trigger('click')
    await flushPromises()
    expect(view.text()).toContain('My name is Asha.')
    expect(view.text()).not.toContain('Start recording')
    expect(view.text()).toContain('Recording needs this page on this computer')
  })
})
