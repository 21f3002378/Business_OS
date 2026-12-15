import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { acceptLink, lookAtLink } from '@/api/people.js'
import { useSessionStore } from '@/stores/session.js'
import JoinView from '@/views/JoinView.vue'

vi.mock('@/api/people.js', () => ({ acceptLink: vi.fn(), lookAtLink: vi.fn() }))
const replace = vi.fn()
vi.mock('vue-router', () => ({ useRouter: () => ({ replace }), RouterLink: { template: '<a><slot /></a>' } }))

async function open(found, loggedIn) {
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.ensureLoaded = vi.fn().mockResolvedValue()
  session.load = vi.fn().mockResolvedValue()
  session.user = loggedIn ? { id: 1, email: 'me@example.test' } : null
  lookAtLink.mockResolvedValue(found)
  window.location.hash = '#tok'
  const wrapper = mount(JoinView, { global: { plugins: [PrimeVue] } })
  await flushPromises()
  return wrapper
}

describe('the page of a link', () => {
  beforeEach(() => vi.resetAllMocks())

  it('lets an owner choose a password for the login that was made', async () => {
    const wrapper = await open({ kind: 'owner', email: 'new@example.test' }, false)
    expect(wrapper.text()).toContain('Choose a password for new@example.test')
    expect(wrapper.find('#join-email').element.disabled).toBe(true)
  })

  it('joins a second company with the login that is open, without a password', async () => {
    const wrapper = await open({ kind: 'staff', company_name: 'Diya', person_name: 'Meera' }, true)
    expect(wrapper.text()).toContain('logged in as me@example.test')
    acceptLink.mockResolvedValue({})
    await wrapper.findAll('button').find((b) => b.text().startsWith('Join Diya')).trigger('click')
    await flushPromises()
    expect(acceptLink).toHaveBeenCalledWith({ token: 'tok' })
    expect(replace).toHaveBeenCalledWith({ name: 'home' })
  })

  it('asks a new person for an email and a password', async () => {
    const wrapper = await open({ kind: 'staff', company_name: 'Diya', person_name: 'Meera' }, false)
    expect(wrapper.find('#join-email').element.disabled).toBe(false)
  })
})
