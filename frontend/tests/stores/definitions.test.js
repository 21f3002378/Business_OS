import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as api from '@/api/definitions.js'
import {
  extraWaits,
  useOwnListsStore,
  useWorkflowsStore,
  workflowValues,
} from '@/stores/definitions.js'

import { handIn, listLine, quoteCard, videoCard } from '../definitions.js'

vi.mock('@/api/definitions.js', () => ({
  getWorkflows: vi.fn(),
  previewWorkflow: vi.fn(),
  saveWorkflowVersion: vi.fn(),
  getOwnLists: vi.fn(),
  getList: vi.fn(),
  copyList: vi.fn(),
  changeList: vi.fn(),
  newTextPlan: vi.fn(),
}))

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
})

describe('the values of a workflow editor', () => {
  const unchanged = (card) => ({
    settings: Object.fromEntries(card.settings.map((each) => [each.key, each.value])),
    on: Object.fromEntries(card.steps.filter((s) => s.optional).map((s) => [s.key, !s.off])),
    waits: Object.fromEntries(card.steps.map((s) => [s.key, extraWaits(s)])),
  })

  it('sends only a setting that changed', () => {
    const card = quoteCard()
    expect(workflowValues(card, unchanged(card))).toEqual({})
    const chosen = unchanged(card)
    chosen.settings.follow_up_after_days = 5
    expect(workflowValues(card, chosen)).toEqual({ settings: { follow_up_after_days: 5 } })
  })

  it('sends every step that is off, and the owner’s waits of every step', () => {
    const card = videoCard()
    const chosen = unchanged(card)
    expect(workflowValues(card, chosen)).toEqual({ off: [] })
    chosen.on.picture = false
    chosen.waits.check = ['picture']
    expect(workflowValues(card, chosen)).toEqual({
      off: ['picture'],
      waits: { cut: [], picture: [], check: ['picture'] },
    })
  })

  it('knows the waits the owner added on top of the file’s', () => {
    expect(extraWaits({ after: ['cut', 'picture'], fixed_after: ['cut'] })).toEqual(['picture'])
    // A wait the owner added before can be taken away: the waits are sent, empty
    const card = videoCard({
      steps: videoCard().steps.map((s) =>
        s.key === 'check' ? { ...s, after: ['cut', 'picture'] } : s,
      ),
    })
    const chosen = unchanged(card)
    chosen.waits.check = []
    expect(workflowValues(card, chosen).waits).toEqual({ cut: [], picture: [], check: [] })
  })
})

describe('the workflows store', () => {
  it('loads the cards and puts the saved card in its place', async () => {
    api.getWorkflows.mockResolvedValue({ workflows: [quoteCard(), videoCard()] })
    const workflows = useWorkflowsStore()
    await workflows.load('c1')
    expect(workflows.cardOf('quote').version).toBe(1)

    const saved = quoteCard({ version: 2, label: 'Version 2, yours', as_it_came: false })
    api.saveWorkflowVersion.mockResolvedValue({ version: 2, workflow: saved })
    await workflows.save('quote', { settings: { follow_up_after_days: 5 } })
    expect(api.saveWorkflowVersion).toHaveBeenCalledWith('c1', 'quote', {
      settings: { follow_up_after_days: 5 },
    })
    expect(workflows.cardOf('quote').label).toBe('Version 2, yours')
    expect(workflows.cards).toHaveLength(2)
  })

  it('keeps the error of a load', async () => {
    api.getWorkflows.mockRejectedValue(new Error('No.'))
    const workflows = useWorkflowsStore()
    await workflows.load('c1')
    expect(workflows.error.message).toBe('No.')
  })
})

describe('the lists store', () => {
  it('keeps a copy as the open list and as its line', async () => {
    api.getOwnLists.mockResolvedValue({ lists: [listLine('checklist', 'video_hand_in')] })
    const lists = useOwnListsStore()
    await lists.load('c1')
    api.copyList.mockResolvedValue(handIn({ yours: true, label: 'Version 1, yours' }))
    await lists.copy('checklist', 'video_hand_in')

    expect(api.copyList).toHaveBeenCalledWith('c1', 'checklist', 'video_hand_in')
    expect(lists.open.yours).toBe(true)
    expect(lists.lists).toHaveLength(1)
    expect(lists.lists[0]).not.toHaveProperty('body')
    expect(lists.lists[0].label).toBe('Version 1, yours')
  })

  it('adds a new text plan to the lines', async () => {
    api.getOwnLists.mockResolvedValue({ lists: [] })
    const lists = useOwnListsStore()
    await lists.load('c1')
    api.newTextPlan.mockResolvedValue({ ...listLine('text', 'own_reply'), body: {} })
    await lists.newPlan('Reply')
    expect(api.newTextPlan).toHaveBeenCalledWith('c1', 'Reply', undefined)
    expect(lists.lists.map((each) => each.key)).toEqual(['own_reply'])
  })
})
