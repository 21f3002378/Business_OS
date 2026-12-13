import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { effectScope, nextTick, ref } from 'vue'

import { usePolling } from '@/composables/usePolling.js'

let scope

beforeEach(() => {
  vi.useFakeTimers()
  scope = effectScope()
})

afterEach(() => {
  scope.stop()
  vi.useRealTimers()
})

describe('usePolling', () => {
  it('asks again and again, until there is nothing to wait for', async () => {
    const delay = ref(1000)
    const load = vi.fn(async () => {})
    scope.run(() => usePolling(load, () => delay.value))

    await vi.advanceTimersByTimeAsync(3000)
    expect(load).toHaveBeenCalledTimes(3)

    delay.value = null
    await nextTick()
    await vi.advanceTimersByTimeAsync(10_000)
    expect(load).toHaveBeenCalledTimes(3)
  })

  it('starts when something begins to happen', async () => {
    const delay = ref(null)
    const load = vi.fn(async () => {})
    scope.run(() => usePolling(load, () => delay.value))
    await vi.advanceTimersByTimeAsync(5000)
    expect(load).not.toHaveBeenCalled()

    delay.value = 1000
    await nextTick()
    await vi.advanceTimersByTimeAsync(1000)
    expect(load).toHaveBeenCalledTimes(1)
  })

  it('waits for a slow answer before it asks again', async () => {
    let answer
    const load = vi.fn(() => new Promise((resolve) => (answer = resolve)))
    scope.run(() => usePolling(load, () => 1000))

    await vi.advanceTimersByTimeAsync(5000)
    expect(load).toHaveBeenCalledTimes(1)

    answer()
    await vi.advanceTimersByTimeAsync(1000)
    expect(load).toHaveBeenCalledTimes(2)
  })

  it('stops with the page that asked, also while an answer is on its way', async () => {
    let answer
    const load = vi.fn(() => new Promise((resolve) => (answer = resolve)))
    scope.run(() => usePolling(load, () => 1000))
    await vi.advanceTimersByTimeAsync(1000)

    scope.stop()
    answer()
    await vi.advanceTimersByTimeAsync(5000)

    expect(load).toHaveBeenCalledTimes(1)
  })

  it('does not ask from a hidden tab', async () => {
    const load = vi.fn(async () => {})
    const hidden = vi.spyOn(document, 'hidden', 'get').mockReturnValue(true)
    scope.run(() => usePolling(load, () => 1000))
    await vi.advanceTimersByTimeAsync(3000)
    expect(load).not.toHaveBeenCalled()

    hidden.mockReturnValue(false)
    await vi.advanceTimersByTimeAsync(1000)
    expect(load).toHaveBeenCalledTimes(1)
  })
})
