import { describe, expect, it } from 'vitest'

import { menuOf } from '@/lib/menu.js'
import { buttonsFor, WORK_STATES } from '@/lib/peopleWork.js'

const session = (isOwner, packs = ['inventory']) => ({
  isOwner,
  hasPack: (pack) => packs.includes(pack),
})

describe('buttonsFor', () => {
  it('shows only the steps that may be taken, in a fixed order', () => {
    expect(buttonsFor(['send_back', 'accept']).map((b) => b.step)).toEqual(['accept', 'send_back'])
    expect(buttonsFor([])).toEqual([])
  })

  it('asks for words when work is sent back', () => {
    expect(buttonsFor(['send_back'])[0].note).toBe('needed')
  })

  it('has words for every state', () => {
    for (const state of ['given', 'started', 'handed_in', 'sent_back', 'done', 'cancelled']) {
      expect(WORK_STATES[state]).toBeTruthy()
    }
  })
})

describe('the menu', () => {
  it('gives staff My work, Office and Stock, and no money', () => {
    expect(menuOf(session(false)).map((e) => e.name)).toEqual(['home', 'office', 'chat', 'my-work', 'stock'])
  })

  it('does not give the owner My work', () => {
    expect(menuOf(session(true)).map((e) => e.name)).not.toContain('my-work')
  })
})
