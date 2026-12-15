import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { getCredits } from '@/api/wallet.js'
import { useCreditsStore } from '@/stores/credits.js'

vi.mock('@/api/wallet.js', () => ({ getCredits: vi.fn(), askForCredits: vi.fn() }))

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
})

describe('the credits store', () => {
  it('writes the price after a button only when credits are on', async () => {
    const store = useCreditsStore()
    getCredits.mockResolvedValue({ on: true, credits_left: 80, low: false, asked: false, prices: { 'inv.restock': 10, 'org.hire': 1, free: 0 } })
    await store.load('c1')
    expect(store.priceWords('inv.restock')).toBe(' · 10 credits')
    expect(store.priceWords('org.hire')).toBe(' · 1 credit')
    expect(store.priceWords('free')).toBe('')
    expect(store.priceWords('unknown')).toBe('')
  })

  it('writes nothing while credits are off', async () => {
    const store = useCreditsStore()
    getCredits.mockResolvedValue({ on: false, credits_left: 100, low: false, asked: false, prices: { 'inv.restock': 10 } })
    await store.load('c1')
    expect(store.priceWords('inv.restock')).toBe('')
  })

  it('shows nothing when the wallet cannot be read', async () => {
    const store = useCreditsStore()
    getCredits.mockRejectedValue(new Error('no'))
    await store.load('c1')
    expect(store.priceWords('inv.restock')).toBe('')
  })
})
