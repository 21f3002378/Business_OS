import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as auth from '@/api/auth.js'
import RegisterView from '@/views/RegisterView.vue'

vi.mock('@/api/auth.js')
const replace = vi.fn()
vi.mock('vue-router', () => ({
  useRouter: () => ({ replace }),
  RouterLink: { template: '<a><slot /></a>' },
}))

describe('making your own login', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.resetAllMocks()
  })

  it('refuses two different passwords and sends nothing', async () => {
    const wrapper = mount(RegisterView, { global: { plugins: [PrimeVue] } })
    await wrapper.find('#register-email').setValue('a@example.test')
    await wrapper.find('#register-password').setValue('one-password-1')
    await wrapper.find('#register-again').setValue('another-pass-2')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(wrapper.text()).toContain('not the same')
    expect(auth.registerOwner).not.toHaveBeenCalled()
  })
})
