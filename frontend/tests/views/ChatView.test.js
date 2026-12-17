import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { getMessages, giveWork, listRooms, markRead, sendMessage } from '@/api/chat.js'
import { useStreamStore } from '@/stores/live.js'
import { useSessionStore } from '@/stores/session.js'
import ChatView from '@/views/ChatView.vue'

import { ME } from '../helpers.js'

const openTask = vi.fn()
vi.mock('@/composables/useOpenTask.js', () => ({ useOpenTask: () => ({ openTask }) }))

vi.mock('@/api/chat.js', () => ({
  listRooms: vi.fn(),
  getMessages: vi.fn(),
  sendMessage: vi.fn(),
  markRead: vi.fn(),
  giveWork: vi.fn(),
}))

const ROOM = { id: 'r1', kind: 'company', title: 'Banyan', unread: 2, owner_reads: true }
const message = (changes) => ({
  id: 'm1',
  seq: 1,
  kind: 'text',
  text: 'Good morning',
  by_name: 'Meera',
  by_ai: false,
  mine: false,
  thread_id: null,
  task_id: null,
  approval_id: null,
  status: null,
  at: '2026-12-16T08:00:00Z',
  ...changes,
})
const RAVI = { id: 'p1', name: 'Ravi', title: 'Developer', ai: false, requests: [], may_give: true }
const ROHAN = {
  id: 'p2',
  name: 'Rohan',
  title: 'Finance',
  ai: true,
  requests: [{ type: 'finance.review', title: 'Review the bills' }],
  may_give: false,
}

let wrapper

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = ME.user
  session.memberships = ME.memberships
  listRooms.mockResolvedValue({ rooms: [ROOM] })
  getMessages.mockResolvedValue({
    room: ROOM,
    messages: [message()],
    people: [RAVI, ROHAN],
    answering: [{ name: 'Aditi', title: 'CEO' }],
  })
  markRead.mockResolvedValue(null)
})
afterEach(() => wrapper?.unmount())

async function show() {
  wrapper = mount(ChatView, {
    global: { plugins: [PrimeVue], stubs: { RouterLink: { template: '<a><slot /></a>' } } },
  })
  await flushPromises()
}

describe('the chat page', () => {
  it('shows the room, its messages and that the owner can read it', async () => {
    await show()

    expect(wrapper.text()).toContain('Banyan')
    expect(wrapper.text()).toContain('The owner can read this room.')
    expect(wrapper.text()).toContain('Good morning')
    expect(markRead).toHaveBeenCalledWith(expect.anything(), 'r1', 1)
  })

  it('sends what is written and reads the room again', async () => {
    sendMessage.mockResolvedValue(message({ id: 'm2', seq: 2, mine: true }))
    await show()

    await wrapper.get('textarea').setValue('Hello all')
    await wrapper.get('form.composer').trigger('submit')
    await flushPromises()

    expect(sendMessage).toHaveBeenCalledWith(expect.anything(), 'r1', 'Hello all')
    expect(getMessages).toHaveBeenCalledTimes(2)
  })

  it('lets the owner write in another room while a line is on its way (review 3)', async () => {
    listRooms.mockResolvedValue({ rooms: [ROOM, { ...ROOM, id: 'r2', title: 'Technology' }] })
    let arrive
    sendMessage.mockReturnValue(new Promise((resolve) => (arrive = resolve)))
    await show()

    await wrapper.get('textarea').setValue('Hello all')
    await wrapper.get('form.composer').trigger('submit')
    await flushPromises()
    await wrapper.findAll('button.room')[1].trigger('click')
    await flushPromises()
    await wrapper.get('textarea').setValue('A new line')

    expect(wrapper.get('form.composer button[type="submit"]').attributes('disabled')).toBeUndefined()
    arrive(message({ id: 'm2', seq: 2, mine: true }))
    await flushPromises()
    // The line of the other room is not wiped when the first one arrives
    expect(wrapper.get('textarea').element.value).toBe('A new line')
  })

  it('shows a failed send next to the box and keeps the words', async () => {
    sendMessage.mockRejectedValue(new Error('Something went wrong on our side.'))
    await show()

    await wrapper.get('textarea').setValue('Hello all')
    await wrapper.get('form.composer').trigger('submit')
    await flushPromises()

    expect(wrapper.get('form.composer .send-error').text()).toContain('Something went wrong')
    expect(wrapper.get('textarea').element.value).toBe('Hello all')
  })

  it('gives a person work with a title, and an AI employee one of its kinds of work', async () => {
    giveWork.mockResolvedValue(message({ kind: 'work' }))
    await show()

    await wrapper.get('select').setValue('p1')
    await wrapper.get('input').setValue('Fix the footer')
    await wrapper.get('.give form').trigger('submit')
    await flushPromises()
    expect(giveWork).toHaveBeenLastCalledWith(expect.anything(), 'r1', {
      member_id: 'p1',
      title: 'Fix the footer',
    })

    await wrapper.get('select').setValue('p2')
    await wrapper
      .findAll('.give button')
      .find((b) => b.text() === 'Review the bills')
      .trigger('click')
    await flushPromises()
    expect(giveWork).toHaveBeenLastCalledWith(expect.anything(), 'r1', {
      member_id: 'p2',
      type: 'finance.review',
    })
  })

  it('shows a replying line under its work and the status of the work', async () => {
    getMessages.mockResolvedValue({
      room: ROOM,
      messages: [
        message({ id: 'w', kind: 'work', text: 'Ravi: Footer', status: 'handed_in' }),
        message({ id: 'x', seq: 2, text: 'Done it', thread_id: 'w' }),
      ],
      people: [],
    })
    await show()

    expect(wrapper.get('.line.work').text()).toContain('To check')
    expect(wrapper.get('.thread').text()).toContain('Done it')
  })

  it('opens the task of a card with "Look at it"', async () => {
    getMessages.mockResolvedValue({
      room: ROOM,
      messages: [message({ kind: 'card', text: 'A reminder waits', task_id: 't-9' })],
      people: [],
      answering: [],
    })
    wrapper = mount(ChatView, {
      global: { plugins: [PrimeVue], stubs: { RouterLink: { template: '<a><slot /></a>' } } },
    })
    await flushPromises()

    await wrapper
      .findAll('button')
      .find((each) => each.text() === 'Look at it')
      .trigger('click')

    expect(openTask).toHaveBeenCalledWith('t-9')
  })

  it('says who answers in the room', async () => {
    wrapper = mount(ChatView, {
      global: { plugins: [PrimeVue], stubs: { RouterLink: { template: '<a><slot /></a>' } } },
    })
    await flushPromises()

    expect(wrapper.text()).toContain('Who answers here: @Aditi (CEO).')
  })

  it('asks for the new messages when the stream says the chat changed', async () => {
    await show()
    getMessages.mockClear()

    useStreamStore().change = { what: ['chat'] }
    await flushPromises()

    expect(getMessages).toHaveBeenCalledWith(expect.anything(), 'r1', 1)
  })
})
