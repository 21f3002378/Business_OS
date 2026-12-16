import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { getMyWork } from '@/api/people.js'
import { TEXTS } from '@/lib/i18n.js'
import { useSessionStore } from '@/stores/session.js'
import MyWorkView from '@/views/MyWorkView.vue'

import { ME } from '../helpers.js'

vi.mock('@/api/people.js', () => ({
  getMyWork: vi.fn(),
  takeStep: vi.fn(),
  getAttendance: vi.fn(() => Promise.resolve({ day: '2026-12-16', me: 'p1', people: [] })),
  setAttendance: vi.fn(),
}))

const work = {
  id: 'w1',
  title: 'Fix the footer',
  status: 'given',
  person_id: 'p1',
  person_name: 'Ravi',
  created_at: '2026-12-15T08:00:00Z',
  notes: [],
  may: ['start'],
  by_owner: false,
  due_on: '2026-12-18',
  late: true,
}
let wrapper

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = { ...ME.user, language: 'hi' }
  session.memberships = ME.memberships.map((m) => ({ ...m, role: 'staff' }))
  session.selectCompany('c-real')
  getMyWork.mockResolvedValue({ person_id: 'p1', mine: [work], to_check: [] })
})
afterEach(() => wrapper?.unmount())

describe('My work in Hindi', () => {
  it('shows the fixed words in Hindi and none of the English ones', async () => {
    wrapper = mount(MyWorkView, { global: { plugins: [PrimeVue], stubs: { RouterLink: true, ListReminders: true } } })
    await flushPromises()

    const text = wrapper.text()
    for (const key of ['work.title', 'work.to_do', 'work.state.given', 'work.late', 'work.step.start']) {
      expect(text, key).toContain(TEXTS.hi[key])
      expect(text, key).not.toContain(TEXTS.en[key])
    }
    expect(text).toContain('Fix the footer')
  })
})
