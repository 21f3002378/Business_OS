import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as api from '@/api/ownPosts.js'
import { markPerson } from '@/api/posts.js'
import {
  SORT,
  WRITE,
  designOf,
  draftFromDesign,
  emptyDraft,
  exampleReady,
  newWork,
  problemsOf,
  thenPair,
  useOwnPostsStore,
} from '@/stores/ownPosts.js'

import { FORM, design, ownCard } from '../ownPosts.js'

vi.mock('@/api/ownPosts.js', () => ({
  getOwnPostForm: vi.fn(),
  listOwnPosts: vi.fn(),
  getOwnPost: vi.fn(),
  createOwnPost: vi.fn(),
  saveOwnPost: vi.fn(),
  getExamPrice: vi.fn(),
  startExam: vi.fn(),
  addOwnPost: vi.fn(),
  useOwnPostVersion: vi.fn(),
}))
vi.mock('@/api/posts.js', () => ({ markPerson: vi.fn() }))

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
})

describe('the draft of an own post', () => {
  it('gives back the design it was made from, with the sort keys and the pinned plan', () => {
    const given = design()
    expect(designOf(draftFromDesign(given))).toEqual(given)
  })

  it('keeps the right sort of an example when the sort is renamed', () => {
    const draft = draftFromDesign(design())
    draft.works[0].settings.sorts[1].label = 'Wants to order'
    const sent = designOf(draft)
    // The key stays, so the example still points at the same sort
    expect(sent.examples[3].right[0]).toEqual({ sort: 'order' })
    expect(sent.works[0].settings.sorts[1]).toMatchObject({ key: 'order', label: 'Wants to order' })
  })

  it('sends the label of a new sort, which has no key yet', () => {
    const draft = emptyDraft()
    draft.works = [newWork(SORT, FORM)]
    const [first, second] = draft.works[0].settings.sorts
    Object.assign(first, { label: 'Price question', means: 'asks the price' })
    Object.assign(second, { label: 'Other', means: 'anything else' })
    draft.examples[0].text = 'How much is it?'
    draft.examples[0].right[draft.works[0].uid] = { sort: first.uid }
    const sent = designOf(draft)
    expect(sent.works[0].settings.sorts[0]).toEqual({
      label: 'Price question',
      means: 'asks the price',
      to_owner: false,
    })
    expect(sent.examples).toEqual([{ text: 'How much is it?', right: [{ sort: 'Price question' }] }])
  })

  it('joins a reply to a sort only when a write comes after the sort', () => {
    expect(thenPair([{ ability: SORT }, { ability: WRITE }])).toEqual({ from: 0, to: 1 })
    expect(thenPair([{ ability: WRITE }, { ability: SORT }])).toBeNull()
    expect(thenPair([{ ability: SORT }])).toBeNull()
  })

  it('drops the pinned version when another plan is chosen, and the schedule without a write', () => {
    const draft = draftFromDesign(design({ schedule: 'every_day' }))
    draft.works[1].settings = { plan: 'short_reply' }
    expect(designOf(draft).works[1].settings).toEqual({ plan: 'short_reply' })
    draft.works = [draft.works[0]]
    draft.then = false
    expect(designOf(draft).schedule).toBeNull()
  })

  it('says what stops a save in plain words', () => {
    expect(problemsOf(emptyDraft())).toEqual([
      'Give the post a title of 3 to 60 letters.',
      'Choose its department.',
      'Say in one line what it does.',
      'Choose one to three kinds of work.',
    ])
    expect(problemsOf(draftFromDesign(design()))).toEqual([])
  })

  it('counts an example ready only with a message and a sort of the post', () => {
    const draft = draftFromDesign(design())
    expect(draft.examples.every((example) => exampleReady(example, draft.works))).toBe(true)
    draft.examples[0].right[draft.works[0].uid].sort = 'not-a-sort'
    expect(exampleReady(draft.examples[0], draft.works)).toBe(false)
  })
})

describe('the store of own posts', () => {
  it('saves a new post with POST and a known one with PUT', async () => {
    const store = useOwnPostsStore()
    store.companyId = 'c-sample'
    api.createOwnPost.mockResolvedValue(ownCard())
    await store.save(draftFromDesign(design()))
    expect(api.createOwnPost).toHaveBeenCalledWith('c-sample', design())
    expect(store.card.key).toBe('own_1')

    api.saveOwnPost.mockResolvedValue(ownCard({ version: 2, newest_version: 2 }))
    await store.save(draftFromDesign(design({ title: 'Reply helper' })))
    expect(api.saveOwnPost).toHaveBeenCalledWith('c-sample', 'own_1', design({ title: 'Reply helper' }))
    expect(store.card.version).toBe(2)
  })

  it('asks the price, the test, add and use for the version that is open', async () => {
    const store = useOwnPostsStore()
    api.getOwnPost.mockResolvedValue(ownCard({ version: 2 }))
    await store.open('c-sample', 'own_1', 2)
    api.getExamPrice.mockResolvedValue({ credits: 10, line: 'This costs 10 credits.' })
    api.startExam.mockResolvedValue({ task_id: 't1', is_new: true })
    api.addOwnPost.mockResolvedValue(ownCard({ version: 2 }))
    await store.examPrice()
    await store.startExam()
    await store.add()
    expect(api.getExamPrice).toHaveBeenCalledWith('c-sample', 'own_1', 2)
    expect(api.startExam).toHaveBeenCalledWith('c-sample', 'own_1', 2)
    expect(api.addOwnPost).toHaveBeenCalledWith('c-sample', 'own_1', 2, undefined)
  })

  it('marks a person through the posts and reads the card again', async () => {
    const store = useOwnPostsStore()
    api.getOwnPost.mockResolvedValue(ownCard())
    await store.open('c-sample', 'own_1')
    await store.markPerson('Neha')
    expect(markPerson).toHaveBeenCalledWith('c-sample', 'own_1', 'Neha')
    expect(api.getOwnPost).toHaveBeenLastCalledWith('c-sample', 'own_1', 1)
  })

  it('forgets the card of another company', async () => {
    const store = useOwnPostsStore()
    api.getOwnPost.mockResolvedValue(ownCard())
    await store.open('c-sample', 'own_1')
    api.listOwnPosts.mockResolvedValue({ posts: [] })
    await store.loadList('c-other')
    expect(store.card).toBeNull()
  })
})
