import { describe, expect, it, vi } from 'vitest'

import { ApiError } from '@/api/client.js'
import { remoteList, remoteRecord } from '@/lib/remote.js'

/** Answers the test gives by hand, to control their order. */
function byHand() {
  const answers = []
  const fetcher = vi.fn(
    () => new Promise((resolve, reject) => answers.push({ resolve, reject })),
  )
  return { fetcher, answers }
}

const DOWN = new ApiError(0, 'network_error', 'BusinessOS cannot be reached.')

describe('remoteRecord', () => {
  it("never shows one company's data under another's name", async () => {
    const { fetcher, answers } = byHand()
    const record = remoteRecord(fetcher)

    const first = record.load('c-a')
    const second = record.load('c-b')
    answers[1].resolve('data of b')
    answers[0].resolve('data of a')
    await Promise.all([first, second])

    expect(record.data.value).toBe('data of b')
    expect(record.loading.value).toBe(false)

    record.load('c-a')
    expect(record.data.value).toBeNull()
  })

  it('keeps the numbers on screen while it refreshes the same company', async () => {
    const { fetcher, answers } = byHand()
    const record = remoteRecord(fetcher)
    const first = record.load('c-a')
    answers[0].resolve('old')
    await first

    const again = record.load('c-a')
    expect(record.data.value).toBe('old')
    answers[1].resolve('new')
    await again
    expect(record.data.value).toBe('new')
  })

  it('keeps the error until the next try', async () => {
    const fetcher = vi.fn().mockRejectedValueOnce(DOWN).mockResolvedValueOnce('data')
    const record = remoteRecord(fetcher)

    await record.load('c-a')
    expect(record.error.value.message).toBe('BusinessOS cannot be reached.')

    await record.load('c-a')
    expect(record.error.value).toBeNull()
    expect(record.data.value).toBe('data')
  })
})

describe('remoteList', () => {
  const page = (items, nextCursor = null) => ({ items, nextCursor })

  it('adds the next page below the first', async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(page([1, 2], 'next')).mockResolvedValueOnce(page([3]))
    const list = remoteList(fetcher)

    await list.load('c-a', { kind: 'income' })
    expect(list.nextCursor.value).toBe('next')
    await list.loadMore()

    expect(list.items.value).toEqual([1, 2, 3])
    expect(list.nextCursor.value).toBeNull()
    expect(fetcher).toHaveBeenLastCalledWith('c-a', { kind: 'income', cursor: 'next' })
  })

  it('clears the list when the filter changes, and drops late answers', async () => {
    const { fetcher, answers } = byHand()
    const list = remoteList(fetcher)
    const all = list.load('c-a')
    answers[0].resolve(page([1, 2], 'next'))
    await all

    const more = list.loadMore()
    const filtered = list.load('c-a', { kind: 'expense' })
    expect(list.items.value).toBeNull()
    answers[2].resolve(page([9]))
    answers[1].resolve(page([3]))
    await Promise.all([more, filtered])

    expect(list.items.value).toEqual([9])
  })

  it('keeps what is shown when the next page fails, so it can be tried again', async () => {
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(page([1], 'next'))
      .mockRejectedValueOnce(DOWN)
      .mockResolvedValueOnce(page([2]))
    const list = remoteList(fetcher)
    await list.load('c-a')

    await list.loadMore()
    expect(list.items.value).toEqual([1])
    expect(list.error.value).toBe(DOWN)

    await list.loadMore()
    expect(list.items.value).toEqual([1, 2])
    expect(list.error.value).toBeNull()
  })
})
