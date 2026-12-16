import { describe, expect, it } from 'vitest'

import { merged, statusWords, threadsOf } from '@/lib/chat.js'

const line = (id, seq, thread_id = null) => ({ id, seq, thread_id, text: id })

describe('threadsOf', () => {
  it('puts a reply under the line it answers and keeps the order', () => {
    const found = threadsOf([line('a', 1), line('b', 2), line('r', 3, 'a'), line('c', 4)])
    expect(found.map((each) => each.message.id)).toEqual(['a', 'b', 'c'])
    expect(found[0].replies.map((each) => each.id)).toEqual(['r'])
  })

  it('shows a reply whose line is not here as a line of its own', () => {
    const found = threadsOf([line('r', 3, 'gone')])
    expect(found.map((each) => each.message.id)).toEqual(['r'])
  })
})

describe('merged', () => {
  it('keeps one line when the same message arrives twice', () => {
    const found = merged([line('a', 1)], [line('a', 1), line('b', 2)])
    expect(found.map((each) => each.id)).toEqual(['a', 'b'])
  })
})

describe('statusWords', () => {
  it('says the status in plain words', () => {
    expect(statusWords('handed_in')).toBe('To check')
    expect(statusWords(null)).toBe('')
  })
})
