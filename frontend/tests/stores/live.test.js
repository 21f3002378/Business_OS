import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { effectScope, nextTick, ref } from 'vue'

import { useFollowing } from '@/composables/useFollowing.js'
import { useStream } from '@/composables/useStream.js'
import { useSessionStore } from '@/stores/session.js'
import { useStreamStore } from '@/stores/live.js'

import { FakeEventSource, ME } from '../helpers.js'

let stream
let scope

beforeEach(() => {
  vi.useFakeTimers()
  vi.stubGlobal('EventSource', FakeEventSource)
  FakeEventSource.all = []
  localStorage.clear()
  setActivePinia(createPinia())
  stream = useStreamStore()
  scope = effectScope()
})

afterEach(() => {
  scope.stop()
  stream.listenTo(null)
  vi.useRealTimers()
})

describe('the stream', () => {
  it('tells several changes at the same moment once', async () => {
    stream.listenTo('c1')
    expect(FakeEventSource.last.url).toBe('/api/v1/companies/c1/stream')
    const told = vi.fn()
    scope.run(() => useFollowing(told, () => null))

    FakeEventSource.last.say('changed', { what: ['task'] })
    FakeEventSource.last.say('changed', { what: ['employee', 'task'] })
    await vi.advanceTimersByTimeAsync(300)

    expect(stream.connected).toBe(true)
    expect(stream.change).toEqual({ what: ['task', 'employee'] })
    expect(told).toHaveBeenCalledTimes(1)
  })

  it('takes a message without details as "anything"', async () => {
    stream.listenTo('c1')
    FakeEventSource.last.say('changed', { what: ['task'] })
    FakeEventSource.last.say('changed', { what: [] })
    await vi.advanceTimersByTimeAsync(300)
    expect(stream.change).toEqual({ what: [] })
  })

  it('connects again after a refusal, and when the line is silent', async () => {
    stream.listenTo('c1')
    FakeEventSource.last.fail(true)
    expect(stream.connected).toBe(false)
    await vi.advanceTimersByTimeAsync(30_000)
    expect(FakeEventSource.all).toHaveLength(2)

    FakeEventSource.last.say('ping')
    await vi.advanceTimersByTimeAsync(39_000)
    expect(FakeEventSource.all).toHaveLength(2)
    await vi.advanceTimersByTimeAsync(1_000)
    expect(FakeEventSource.all).toHaveLength(3)
    expect(FakeEventSource.all[1].closed).toBe(true)
    expect(stream.connected).toBe(false)
  })

  it('leaves a short break to the browser', async () => {
    stream.listenTo('c1')
    FakeEventSource.last.say('ping')
    FakeEventSource.last.fail(false)
    expect(stream.connected).toBe(false)
    await vi.advanceTimersByTimeAsync(3_000)
    FakeEventSource.last.say('changed', { what: [] })
    expect(stream.connected).toBe(true)
    expect(FakeEventSource.all).toHaveLength(1)
  })
})

describe('a page that follows', () => {
  it('asks every few seconds only while there is no stream', async () => {
    const load = vi.fn(async () => {})
    scope.run(() => useFollowing(load, () => 1_000))
    await vi.advanceTimersByTimeAsync(2_000)
    expect(load).toHaveBeenCalledTimes(2)

    stream.listenTo('c1')
    FakeEventSource.last.say('ping')
    await nextTick()
    await vi.advanceTimersByTimeAsync(10_000)
    expect(load).toHaveBeenCalledTimes(2)

    FakeEventSource.last.fail(false)
    await nextTick()
    await vi.advanceTimersByTimeAsync(1_000)
    expect(load).toHaveBeenCalledTimes(3)
  })

  it('does nothing while there is nothing to show', async () => {
    const load = vi.fn(async () => {})
    const shown = ref(false)
    scope.run(() =>
      useFollowing(
        load,
        () => 1_000,
        () => shown.value,
      ),
    )
    stream.listenTo('c1')
    FakeEventSource.last.say('changed', { what: ['task'] })
    await vi.advanceTimersByTimeAsync(5_000)
    expect(load).not.toHaveBeenCalled()
  })
})

describe('the app', () => {
  it('listens to the company on screen, and to nothing in a hidden tab', async () => {
    const session = useSessionStore()
    session.memberships = ME.memberships
    const hidden = vi.spyOn(document, 'hidden', 'get').mockReturnValue(false)
    const look = async (isHidden) => {
      hidden.mockReturnValue(isHidden)
      document.dispatchEvent(new Event('visibilitychange'))
      await nextTick()
    }
    scope.run(() => useStream())
    expect(FakeEventSource.last.url).toContain('/c-sample/')

    session.selectCompany('c-real')
    await nextTick()
    expect(FakeEventSource.all[0].closed).toBe(true)
    expect(FakeEventSource.last.url).toContain('/c-real/')

    await look(true)
    expect(FakeEventSource.last.closed).toBe(true)
    await vi.advanceTimersByTimeAsync(60_000)
    expect(FakeEventSource.all).toHaveLength(2)

    await look(false)
    expect(FakeEventSource.all).toHaveLength(3)
    scope.stop()
    expect(FakeEventSource.last.closed).toBe(true)
  })
})
