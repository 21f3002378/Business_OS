import { describe, expect, it } from 'vitest'

import { livePollDelay, nowSentence, pairsOf } from '@/lib/live.js'

const names = { isha: 'Isha', neha: 'Neha', rohan: 'Rohan' }
const say = (state, changes = {}) =>
  nowSentence({ state, title: 'Restock', waits_for_ids: [], ...changes }, (id) => names[id])

describe('what everybody does now', () => {
  it('is one short line for every state', () => {
    expect(say('working')).toBe('Working: Restock')
    expect(say('waits_for_you')).toBe('Waits for you: Restock')
    expect(say('needs_help')).toBe('Needs help: Restock')
    expect(say('waiting')).toBe('Tries again later: Restock')
    expect(say('comes_next')).toBe('Comes next: Restock')
    expect(say('free')).toBe('Free')
    expect(say('paused')).toBe('Paused')
    expect(say('with_colleagues')).toBe('Waits for colleagues: Restock')
    expect(say('with_colleagues', { waits_for_ids: ['isha', 'neha', 'rohan'] })).toBe(
      'Waits for Isha, Neha and Rohan: Restock',
    )
  })

  it('has one arrow between the same two', () => {
    const ask = (title, to_id) => ({ task_id: title, title, from_id: 'ceo', to_id })
    const pairs = pairsOf([ask('A', 'isha'), ask('B', 'isha'), ask('C', 'neha')])
    expect(pairs.map(({ title, more }) => [title, more])).toEqual([
      ['A', 1],
      ['C', 0],
    ])
  })

  it('is asked for more often while somebody works', () => {
    const members = (...states) => ({ members: states.map((state) => ({ state })) })
    expect(livePollDelay(members('free', 'working'))).toBe(3_000)
    expect(livePollDelay(members('free', 'waits_for_you'))).toBe(30_000)
    expect(livePollDelay(null)).toBe(30_000)
  })
})
