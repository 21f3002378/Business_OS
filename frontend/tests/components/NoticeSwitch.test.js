import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { getPush, switchOff, switchOn } from '@/api/push.js'
import NoticeSwitch from '@/components/control/NoticeSwitch.vue'

vi.mock('@/api/push.js', () => ({ getPush: vi.fn(), switchOn: vi.fn(), switchOff: vi.fn() }))

const SUBSCRIPTION = { endpoint: 'https://push.example.test/a', keys: { p256dh: 'x', auth: 'y' } }
let wrapper
const button = (label) => wrapper.findAll('button').find((b) => b.text() === label)

beforeEach(() => {
  vi.resetAllMocks()
  const subscribe = vi.fn().mockResolvedValue({
    toJSON: () => SUBSCRIPTION,
    endpoint: SUBSCRIPTION.endpoint,
    unsubscribe: vi.fn(),
  })
  vi.stubGlobal('PushManager', class {})
  vi.stubGlobal('Notification', { requestPermission: vi.fn().mockResolvedValue('granted') })
  const registration = {
    pushManager: { subscribe, getSubscription: vi.fn().mockResolvedValue(null) },
  }
  Object.defineProperty(navigator, 'serviceWorker', {
    configurable: true,
    value: {
      register: vi.fn().mockResolvedValue(registration),
      ready: Promise.resolve(registration),
      getRegistration: vi.fn().mockResolvedValue(registration),
    },
  })
})
afterEach(() => {
  wrapper?.unmount()
  vi.unstubAllGlobals()
})

const show = async () => {
  wrapper = mount(NoticeSwitch, { global: { plugins: [PrimeVue] } })
  await flushPromises()
}

describe('the notice on the phone', () => {
  it('shows nothing while the server has no keys', async () => {
    getPush.mockResolvedValue({ available: false, public_key: null, on: false })
    await show()
    expect(wrapper.text()).toBe('')
  })

  it('asks the browser and sends the phone to the server', async () => {
    getPush.mockResolvedValue({ available: true, public_key: 'AQAB', on: false })
    switchOn.mockResolvedValue({ available: true, public_key: 'AQAB', on: true })
    await show()
    await button('Tell me when something waits').trigger('click')
    await flushPromises()
    expect(switchOn).toHaveBeenCalledWith(SUBSCRIPTION)
    expect(button('Stop the notices')).toBeTruthy()
  })

  it('does not subscribe when the browser says no', async () => {
    getPush.mockResolvedValue({ available: true, public_key: 'AQAB', on: false })
    Notification.requestPermission.mockResolvedValue('denied')
    await show()
    await button('Tell me when something waits').trigger('click')
    await flushPromises()
    expect(switchOn).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('did not allow')
  })

  it('stops the notices', async () => {
    getPush.mockResolvedValue({ available: true, public_key: 'AQAB', on: true })
    switchOff.mockResolvedValue({ available: true, public_key: 'AQAB', on: false })
    await show()
    await button('Stop the notices').trigger('click')
    await flushPromises()
    expect(switchOff).toHaveBeenCalled()
    expect(button('Tell me when something waits')).toBeTruthy()
  })
})
