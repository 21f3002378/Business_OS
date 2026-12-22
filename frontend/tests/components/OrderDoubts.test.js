import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as video from '@/api/video.js'
import OrderDoubts from '@/components/clients/OrderDoubts.vue'

vi.mock('@/api/video.js')

const mountIt = () =>
  mount(OrderDoubts, {
    props: { companyId: 'c1', orderId: 'o1' },
    global: { plugins: [PrimeVue] },
  })

const doubt = (more = {}) => ({
  id: 'd1',
  key: 'two_takes',
  source: 'code',
  question: 'You said this twice. Which take should we keep?',
  choices: [
    { key: 'later', label: 'Keep the later, complete one' },
    { key: 'earlier', label: 'Keep the first one' },
  ],
  default: 'later',
  state: 'found',
  answer: null,
  proposed: null,
  defaulted: false,
  words: '',
  ...more,
})

const panel = (more = {}) => ({
  doubts: [doubt()],
  ask: { id: 'm1', text: 'Hello! 1. Which take?', sent_on: null, answer_text: null },
  note: null,
  answer_within_hours: 48,
  ...more,
})

describe('the doubts of a video order (S38-07)', () => {
  beforeEach(() => vi.resetAllMocks())

  it('shows the questions and the one message, and nothing is asked before I sent it', async () => {
    video.getDoubts.mockResolvedValue(panel())
    const wrapper = mountIt()
    await flushPromises()
    expect(wrapper.text()).toContain('Which take should we keep?')
    expect(wrapper.text()).toContain('Not asked yet')
    expect(wrapper.text()).toContain('Hello! 1. Which take?')
    expect(wrapper.text()).not.toContain('Paste what the client wrote back')

    video.doubtsSent.mockResolvedValue(
      panel({
        doubts: [doubt({ state: 'asked' })],
        ask: { id: 'm1', text: 'Hello!', sent_on: '2026-12-22T10:00:00Z', answer_text: null },
      }),
    )
    await wrapper.findAll('button').find((each) => each.text() === 'I sent it').trigger('click')
    await flushPromises()
    expect(video.doubtsSent).toHaveBeenCalledWith('c1', 'o1')
    expect(wrapper.text()).toContain('Paste what the client wrote back')
  })

  it('shows what was found in the answer and uses it only after the press', async () => {
    video.getDoubts.mockResolvedValue(
      panel({
        doubts: [doubt({ state: 'asked', proposed: 'earlier' })],
        ask: { id: 'm1', text: 'Hello!', sent_on: 'x', answer_text: '1 b' },
      }),
    )
    const wrapper = mountIt()
    await flushPromises()
    expect(wrapper.text()).toContain('This is what we found in the answer')
    expect(video.useDoubtAnswers).not.toHaveBeenCalled()
    video.useDoubtAnswers.mockResolvedValue(panel({ doubts: [doubt({ state: 'answered', answer: 'earlier' })] }))
    await wrapper.findAll('button').find((each) => each.text() === 'Use these answers').trigger('click')
    await flushPromises()
    expect(video.useDoubtAnswers).toHaveBeenCalledWith('c1', 'o1', {})
    expect(wrapper.text()).toContain('Answered')
  })

  it('tells that the usual choice was used and offers the note for the client', async () => {
    video.getDoubts.mockResolvedValue(
      panel({
        doubts: [doubt({ state: 'answered', answer: 'later', defaulted: true })],
        note: { id: 'n1', text: 'We went ahead with our usual choices.', sent_on: null, answer_text: null },
      }),
    )
    const wrapper = mountIt()
    await flushPromises()
    expect(wrapper.text()).toContain('the usual choice was used')
    expect(wrapper.text()).toContain('We went ahead with our usual choices.')
  })

  it('says nothing when the company has no video pack', async () => {
    video.getDoubts.mockRejectedValue(Object.assign(new Error('no'), { status: 404 }))
    const wrapper = mountIt()
    await flushPromises()
    expect(wrapper.text()).not.toContain('no')
  })
})
