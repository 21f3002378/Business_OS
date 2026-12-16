import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { dropCard } from '@/api/talk.js'
import TalkMessage from '@/components/talk/TalkMessage.vue'

vi.mock('@/api/talk.js', () => ({ addNote: vi.fn(), dropCard: vi.fn() }))

const message = (more = {}) => ({
  id: 'm2',
  seq: 2,
  by: 'head',
  text: 'I understood this.',
  looked_at: [],
  sources: [],
  offers: [],
  unknown: '',
  remember: null,
  words_by: 'code',
  language: 'en',
  card: {
    group_id: 'g-1',
    words: 'paid 2000 rent',
    things: [
      {
        kind: 'spent',
        label: 'Spent money',
        sentence: 'You spent ₹2,000 on rent.',
        notes: [],
        questions: [],
        problems: [],
        ready: true,
        data: {},
      },
    ],
  },
  ...more,
})

const mountMessage = (more) =>
  mount(TalkMessage, {
    props: { companyId: 'c-a', message: message(more), isSample: true },
    global: {
      plugins: [createPinia(), PrimeVue],
      stubs: { ListenButton: true, RouterLink: true },
    },
  })

beforeEach(() => {
  vi.resetAllMocks()
  dropCard.mockResolvedValue({})
})

describe('TalkMessage', () => {
  it('does not show a card that was said to be not right before', () => {
    const wrapper = mountMessage({ card_dropped: true })
    expect(wrapper.text()).not.toContain('You spent ₹2,000 on rent.')
  })

  it('keeps "Not right" on the server', async () => {
    const wrapper = mountMessage()
    await wrapper
      .findAll('button')
      .find((each) => each.text() === 'Not right')
      .trigger('click')
    await flushPromises()

    expect(dropCard).toHaveBeenCalledWith('c-a', 'm2')
    expect(wrapper.text()).not.toContain('You spent ₹2,000 on rent.')
  })
})
