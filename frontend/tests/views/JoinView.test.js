import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { acceptLink, lookAtLink } from '@/api/people.js'
import { useSessionStore } from '@/stores/session.js'
import JoinView from '@/views/JoinView.vue'

vi.mock('@/api/people.js', () => ({ lookAtLink: vi.fn(), acceptLink: vi.fn() }))

async function open(hash) {
  window.location.hash = hash
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'home', component: { template: '<p>home</p>' } },
      { path: '/login', name: 'login', component: { template: '<p>login</p>' } },
      { path: '/join', component: JoinView },
    ],
  })
  const wrapper = mount(JoinView, { global: { plugins: [PrimeVue, router] } })
  await flushPromises()
  return wrapper
}

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
})

describe('JoinView', () => {
  it('says whom the link is for and takes the token out of the address', async () => {
    lookAtLink.mockResolvedValue({ kind: 'staff', company_name: 'Sitara', person_name: 'Dev', email: null })
    const wrapper = await open('#abc-token-123456')
    expect(lookAtLink).toHaveBeenCalledWith('abc-token-123456')
    expect(wrapper.text()).toContain('Dev, you are asked to join Sitara.')
    expect(window.location.hash).toBe('')
  })

  it('shows the same message for any link that does not work', async () => {
    lookAtLink.mockRejectedValue(new Error('This link does not work any more. Ask for a new one.'))
    const wrapper = await open('#abc-token-123456')
    expect(wrapper.text()).toContain('This link does not work any more')
    expect(wrapper.find('form').exists()).toBe(false)
  })

  it('wants the same password twice before it asks the server', async () => {
    lookAtLink.mockResolvedValue({ kind: 'staff', company_name: 'Sitara', person_name: 'Dev', email: null })
    const wrapper = await open('#abc-token-123456')
    await wrapper.find('#join-email').setValue('dev@example.com')
    await wrapper.find('#join-password').setValue('one-long-password')
    await wrapper.find('#join-again').setValue('another-password')
    await wrapper.find('form').trigger('submit')
    expect(acceptLink).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('Write the same password twice.')
  })

  it('joins and logs in', async () => {
    lookAtLink.mockResolvedValue({ kind: 'staff', company_name: 'Sitara', person_name: 'Dev', email: null })
    acceptLink.mockResolvedValue({ done: true })
    const session = useSessionStore()
    session.login = vi.fn().mockResolvedValue()
    const wrapper = await open('#abc-token-123456')
    await wrapper.find('#join-email').setValue('dev@example.com')
    await wrapper.find('#join-password').setValue('one-long-password')
    await wrapper.find('#join-again').setValue('one-long-password')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(acceptLink).toHaveBeenCalledWith({
      token: 'abc-token-123456',
      email: 'dev@example.com',
      password: 'one-long-password',
    })
    expect(session.login).toHaveBeenCalledWith('dev@example.com', 'one-long-password')
  })
})
