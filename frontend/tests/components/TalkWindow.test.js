import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { askToHire } from '@/api/hiring.js'
import { askForWork } from '@/api/tasks.js'
import { askReady, forgetTalk, getTalk, say, tellHead } from '@/api/talk.js'
import TalkWindow from '@/components/talk/TalkWindow.vue'
import { useSessionStore } from '@/stores/session.js'
import { useStreamStore } from '@/stores/live.js'
import { useTalkStore } from '@/stores/talk.js'

import { ME } from '../helpers.js'

vi.mock('@/api/talk.js', () => ({
  getTalk: vi.fn(),
  say: vi.fn(),
  askReady: vi.fn(),
  forgetTalk: vi.fn(),
  tellHead: vi.fn(),
  dropCard: vi.fn(),
  getNotes: vi.fn(),
  addNote: vi.fn(),
  deleteNote: vi.fn(),
}))
vi.mock('@/api/tasks.js', () => ({ askForWork: vi.fn() }))
vi.mock('@/api/hiring.js', () => ({ askToHire: vi.fn() }))
vi.mock('@/api/live.js', () => ({ getLive: vi.fn(), openStream: vi.fn() }))

const message = (seq, by, text, more = {}) => ({
  id: `m${seq}`,
  seq,
  by,
  text,
  at: '2026-12-15T10:00:00Z',
  looked_at: [],
  sources: [],
  offers: [],
  unknown: '',
  remember: null,
  words_by: by === 'head' ? 'ai' : null,
  language: 'en',
  ...more,
})

const ANSWER = message(2, 'head', 'Your cash is <b>₹900</b>.', {
  looked_at: ['Looks at the money'],
  sources: [{ label: 'Money', to: '/money' }],
  offers: [
    { key: 'work:a', label: 'Order supplies', kind: 'work', member_id: 'h', type: 'a', to: null },
    { key: 'hire', label: 'Hire somebody', kind: 'hire', member_id: null, type: null, to: null },
  ],
  unknown: 'what next month brings.',
})

const TALK = {
  head: { member_id: 'h', name: 'Aditi', title: 'CEO' },
  messages: [message(1, 'owner', 'How much cash?'), ANSWER],
  more: false,
  answering: null,
  can_ask: true,
  why_not: null,
  ready: [{ key: 'free_money', text: 'How much money is free?' }],
}

let wrapper
let router

beforeEach(() => {
  vi.resetAllMocks()
  sessionStorage.clear()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = ME.user
  session.memberships = ME.memberships
  getTalk.mockResolvedValue(TALK)
})
afterEach(() => wrapper?.unmount())

async function mountWindow() {
  const page = { template: '<p />' }
  router = createRouter({
    history: createMemoryHistory(),
    routes: ['/', '/money'].map((path) => ({ path, component: page })),
  })
  await router.push('/')
  useTalkStore().open = true
  wrapper = mount(TalkWindow, { global: { plugins: [PrimeVue, router] } })
  await flushPromises()
  return wrapper
}

const button = (label) => wrapper.findAll('button').find((each) => each.text() === label)

describe('TalkWindow', () => {
  it('shows what was said as text, with where to check it', async () => {
    await mountWindow()

    expect(wrapper.text()).toContain('Aditi, CEO')
    expect(wrapper.text()).toContain('Your cash is <b>₹900</b>.')
    expect(wrapper.find('.messages b').exists()).toBe(false)
    expect(wrapper.text()).toContain('Not known: what next month brings.')
    expect(wrapper.text()).toContain('Looks at the money')
    expect(wrapper.get('.sources a').attributes('href')).toBe('/money')
  })

  it('sends one question once and keeps what was typed until it arrived', async () => {
    say.mockRejectedValueOnce(new Error('The line broke.')).mockResolvedValue({})
    await mountWindow()
    const box = wrapper.get('textarea')

    await box.setValue('And what is owed?')
    await box.trigger('keydown.enter')
    await flushPromises()

    expect(wrapper.text()).toContain('The line broke.')
    expect(useTalkStore().draft).toBe('And what is owed?')

    await box.trigger('keydown.enter')
    await flushPromises()

    const [first, second] = say.mock.calls
    expect(second[1].requestId).toBe(first[1].requestId)
    expect(useTalkStore().draft).toBe('')
  })

  it('starts work only with a click, and once', async () => {
    askForWork.mockResolvedValue({ id: 'task-1' })
    await mountWindow()
    expect(askForWork).not.toHaveBeenCalled()

    button('Order supplies').trigger('click')
    button('Order supplies').trigger('click')
    await flushPromises()

    expect(askForWork).toHaveBeenCalledTimes(1)
    expect(askForWork).toHaveBeenCalledWith('c-sample', { memberId: 'h', type: 'a' })
    expect(router.currentRoute.value.query.task).toBe('task-1')
  })

  it('opens the box to hire with the words the owner asked with', async () => {
    askToHire.mockResolvedValue({ id: 'task-2' })
    await mountWindow()

    await button('Hire somebody').trigger('click')
    expect(wrapper.get('#talk-wish').element.value).toBe('How much cash?')
    expect(askToHire).not.toHaveBeenCalled()

    await wrapper.get('form.hire').trigger('submit')
    await flushPromises()

    expect(askToHire).toHaveBeenCalledWith('c-sample', 'How much cash?')
  })

  it('shows the steps while the answer is made, and waits with the next question', async () => {
    getTalk.mockResolvedValue({
      ...TALK,
      answering: { task_id: 't', looked_at: ['Looks at the stock'] },
    })
    await mountWindow()
    await wrapper.get('textarea').setValue('More?')

    expect(wrapper.get('.answering').text()).toContain('Aditi is looking')
    expect(wrapper.get('.answering').text()).toContain('Looks at the stock')
    expect(button('Send').attributes('disabled')).toBeDefined()
    expect(button('How much money is free?').attributes('disabled')).toBeDefined()
  })

  it('answers a ready question, and says when only those work', async () => {
    getTalk.mockResolvedValue({ ...TALK, can_ask: false, why_not: 'Aditi is paused.' })
    askReady.mockResolvedValue({})
    await mountWindow()

    expect(wrapper.text()).toContain('Aditi is paused. The questions below work without it.')
    expect(wrapper.get('textarea').attributes('disabled')).toBeDefined()
    await button('How much money is free?').trigger('click')
    await flushPromises()

    expect(askReady).toHaveBeenCalledWith('c-sample', expect.objectContaining({ key: 'free_money' }))
  })

  it('talks to another top post and can tell the head a line, word for word', async () => {
    const other = { member_id: 'p', name: 'Priya', title: 'Product manager' }
    const line = message(5, 'head', 'Give Ravi the home page.')
    getTalk.mockImplementation(async (_company, memberId) =>
      memberId === 'p'
        ? { ...TALK, head: other, contacts: [TALK.head, other], messages: [line] }
        : { ...TALK, contacts: [TALK.head, other] },
    )
    tellHead.mockResolvedValue({})
    await mountWindow()
    expect(wrapper.text()).not.toContain('Tell Aditi')

    await button('Priya').trigger('click')
    await flushPromises()

    expect(getTalk).toHaveBeenLastCalledWith('c-sample', 'p')
    expect(wrapper.text()).toContain('Give Ravi the home page.')
    await button('Tell Aditi').trigger('click')
    await flushPromises()
    expect(tellHead).toHaveBeenCalledWith('c-sample', 'm5')
  })

  it('asks again when the stream says something about the talk', async () => {
    await mountWindow()
    const stream = useStreamStore()
    const asked = getTalk.mock.calls.length

    stream.change = { what: ['task'] }
    await flushPromises()
    expect(getTalk).toHaveBeenCalledTimes(asked)

    stream.change = { what: ['talk'] }
    await flushPromises()
    expect(getTalk).toHaveBeenCalledTimes(asked + 1)
  })

  it('deletes the talk only after a second yes', async () => {
    forgetTalk.mockResolvedValue({ deleted: 2 })
    await mountWindow()
    await button('Delete this talk').trigger('click')
    expect(forgetTalk).not.toHaveBeenCalled()

    getTalk.mockResolvedValue({ ...TALK, messages: [] })
    await button('Yes, delete').trigger('click')
    await flushPromises()

    expect(forgetTalk).toHaveBeenCalledWith('c-sample')
    expect(wrapper.findAll('.message')).toHaveLength(0)
  })

  it('stays open on the next page', async () => {
    await mountWindow()
    await router.push('/money')
    await flushPromises()

    expect(useTalkStore().open).toBe(true)
    expect(sessionStorage.getItem('businessos.talk.open')).toBe('yes')
  })
})
