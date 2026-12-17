import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { createPinia, setActivePinia } from 'pinia'

import { getOverview } from '@/api/overview.js'
import { lookAtWritten, saveWritten, undoWritten } from '@/api/writing.js'
import UnderstoodCard from '@/components/writing/UnderstoodCard.vue'

vi.mock('@/api/overview.js', () => ({ getOverview: vi.fn() }))
vi.mock('@/api/writing.js', () => ({
  lookAtWritten: vi.fn(),
  saveWritten: vi.fn(),
  undoWritten: vi.fn(),
}))

const thing = (more = {}) => ({
  kind: 'spent',
  label: 'Spent money',
  sentence: 'You spent ₹2,000 on rent yesterday.',
  notes: [],
  questions: [],
  problems: [],
  ready: true,
  data: { amount_minor: 200000 },
  ...more,
})
const card = (things = [thing()]) => ({ group_id: 'g-1', words: 'paid 2000 rent', things })
const mountCard = (props) =>
  mount(UnderstoodCard, {
    props: { companyId: 'c-a', card: card(), ...props },
    global: { plugins: [PrimeVue] },
  })
const button = (wrapper, label) => wrapper.findAll('button').find((b) => b.text() === label)

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
  getOverview.mockResolvedValue({ currency: 'INR', key_numbers: [] })
})

describe('UnderstoodCard', () => {
  it('says it first and saves only what was seen, with the number of the tap', async () => {
    saveWritten.mockResolvedValue({
      items: [{ id: 'w1', card: 'You spent ₹2,000 on rent yesterday.', undone: false }],
      new: true,
    })
    const wrapper = mountCard()
    expect(wrapper.text()).toContain('You spent ₹2,000 on rent yesterday.')
    expect(saveWritten).not.toHaveBeenCalled()

    await button(wrapper, 'Save').trigger('click')
    await flushPromises()

    expect(saveWritten).toHaveBeenCalledWith('c-a', {
      group_id: 'g-1',
      sentence: 'paid 2000 rent',
      things: [
        {
          kind: 'spent',
          data: { amount_minor: 200000 },
          answers: {},
          seen: 'You spent ₹2,000 on rent yesterday.',
        },
      ],
    })
    expect(wrapper.text()).toContain('Saved.')
  })

  it('shows a card that was saved before as saved, with Undo and without Save', () => {
    const saved = [{ id: 'w1', card: 'You spent ₹2,000 on rent yesterday.', undone: false }]
    const wrapper = mountCard({ card: { ...card(), saved } })
    expect(wrapper.text()).toContain('Saved.')
    expect(button(wrapper, 'Undo')).toBeDefined()
    expect(button(wrapper, 'Save')).toBeUndefined()
  })

  it('loads the key numbers again after a save and after an undo', async () => {
    const item = { id: 'w1', card: 'You spent ₹2,000 on rent yesterday.', undone: false }
    saveWritten.mockResolvedValue({ items: [item], new: true })
    undoWritten.mockResolvedValue({ ...item, undone: true })
    const wrapper = mountCard()

    await button(wrapper, 'Save').trigger('click')
    await flushPromises()
    expect(getOverview).toHaveBeenCalledTimes(1)

    await button(wrapper, 'Undo').trigger('click')
    await wrapper.find('input').setValue('typed twice')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(undoWritten).toHaveBeenCalled()
    expect(getOverview).toHaveBeenCalledTimes(2)
  })

  it('cannot be saved while a problem or a question is open', () => {
    const wrapper = mountCard({
      card: card([
        thing({
          ready: false,
          sentence: '',
          problems: ['Say how much the amount was.'],
        }),
      ]),
    })
    expect(wrapper.text()).toContain('Say how much the amount was.')
    expect(button(wrapper, 'Save').attributes('disabled')).toBeDefined()
  })

  it('asks again with the answer to a question that code could not decide', async () => {
    const question = {
      key: 'item:rose candles',
      text: 'Is “Rose candles” the same as one of these?',
      options: [
        { value: 'abc', label: 'Rose candle' },
        { value: 'new', label: 'No, a new item' },
      ],
    }
    lookAtWritten.mockResolvedValue({ cards: [thing({ sentence: 'You sold 2 Rose candle.' })] })
    const wrapper = mountCard({
      card: card([thing({ ready: false, sentence: '', questions: [question] })]),
    })
    await wrapper.find('input[type=radio][value=abc]').trigger('change')
    await flushPromises()

    expect(lookAtWritten).toHaveBeenCalledWith('c-a', [
      { kind: 'spent', data: { amount_minor: 200000 }, answers: { 'item:rose candles': 'abc' } },
    ])
    expect(wrapper.text()).toContain('You sold 2 Rose candle.')
    expect(button(wrapper, 'Save').attributes('disabled')).toBeUndefined()
  })

  it('takes it back with a reason, and shows it struck through', async () => {
    saveWritten.mockResolvedValue({ items: [{ id: 'w1', card: 'Spent.', undone: false }], new: true })
    undoWritten.mockResolvedValue({
      id: 'w1',
      card: 'Spent.',
      undone: true,
      undone_because: 'Wrong day',
    })
    const wrapper = mountCard()
    await button(wrapper, 'Save').trigger('click')
    await flushPromises()
    await button(wrapper, 'Undo').trigger('click')
    expect(button(wrapper, 'Take it back').attributes('disabled')).toBeDefined()
    await wrapper.find('input').setValue('Wrong day')
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(undoWritten).toHaveBeenCalledWith('c-a', 'w1', 'Wrong day')
    expect(wrapper.text()).toContain('Taken back: Wrong day')
  })

  it('says why when saving fails, and can be pressed again', async () => {
    saveWritten.mockRejectedValueOnce(new Error('This changed since you looked at it.'))
    const wrapper = mountCard()
    await button(wrapper, 'Save').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('This changed since you looked at it.')
    expect(button(wrapper, 'Save').attributes('disabled')).toBeUndefined()
  })
})
