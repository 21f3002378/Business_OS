/** S45-08: ask Vikram which teams a business needs; each team he names can be shown. */
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { addAiPost, listPosts } from '@/api/posts.js'
import { answerOfTask, askVikram } from '@/api/research.js'
import AskResearcher from '@/components/office/AskResearcher.vue'

vi.mock('@/api/posts.js', () => ({ listPosts: vi.fn(), addAiPost: vi.fn() }))
vi.mock('@/api/research.js', () => ({ askVikram: vi.fn(), answerOfTask: vi.fn() }))

const VIKRAM = { posts: [{ key: 'researcher', holder: 'ai', offered_as_ai: true }] }
const ANSWER = {
  state: 'answered',
  lines: ['A video studio usually needs the Sales team and the Studio team.'],
  teams: [
    { key: 'sales', title: 'Sales team' },
    { key: 'studio', title: 'Studio team' },
  ],
  reason: null,
}

beforeEach(() => {
  vi.resetAllMocks()
  vi.useFakeTimers({ shouldAdvanceTime: true })
})
afterEach(() => vi.useRealTimers())

async function open() {
  const wrapper = mount(AskResearcher, {
    props: { companyId: 'c1' },
    global: { plugins: [PrimeVue] },
  })
  await flushPromises()
  return wrapper
}

async function askIt(wrapper) {
  await wrapper.find('input').setValue('Which teams does a video studio need?')
  await wrapper.find('form').trigger('submit')
  await flushPromises()
}

describe('AskResearcher', () => {
  it('says Vikram is working, then shows his lines and a button for each team', async () => {
    listPosts.mockResolvedValue(VIKRAM)
    askVikram.mockResolvedValue({ task_id: 't1' })
    answerOfTask
      .mockResolvedValueOnce({ state: 'working', lines: [], teams: [], reason: null })
      .mockResolvedValueOnce(ANSWER)
    const wrapper = await open()
    await askIt(wrapper)
    expect(askVikram).toHaveBeenCalledWith('c1', 'Which teams does a video studio need?')
    expect(wrapper.text()).toContain('Vikram is reading the research notes')
    await vi.advanceTimersByTimeAsync(2000)
    await flushPromises()
    expect(wrapper.text()).toContain('reading the research notes')
    await vi.advanceTimersByTimeAsync(2000)
    await flushPromises()
    expect(wrapper.text()).toContain('usually needs the Sales team')
    expect(wrapper.text()).toContain('From our research notes.')
    const shows = wrapper.findAll('button').filter((b) => b.text() === 'Show the team')
    expect(shows).toHaveLength(2)
    await shows[1].trigger('click')
    expect(wrapper.emitted('show-team')).toEqual([['studio']])
  })

  it('says when the notes do not know the kind', async () => {
    listPosts.mockResolvedValue(VIKRAM)
    askVikram.mockResolvedValue({ task_id: 't1' })
    answerOfTask.mockResolvedValue({ state: 'not_known', lines: [], teams: [], reason: null })
    const wrapper = await open()
    await askIt(wrapper)
    await vi.advanceTimersByTimeAsync(2000)
    await flushPromises()
    expect(wrapper.text()).toContain('no notes on this yet')
    expect(wrapper.findAll('button').some((b) => b.text() === 'Show the team')).toBe(false)
  })

  it('offers Add Vikram when he is not there, and the box once he is', async () => {
    listPosts
      .mockResolvedValueOnce({ posts: [{ key: 'researcher', holder: null, offered_as_ai: true }] })
      .mockResolvedValueOnce(VIKRAM)
    addAiPost.mockResolvedValue({})
    const wrapper = await open()
    expect(wrapper.find('input').exists()).toBe(false)
    const add = wrapper.findAll('button').find((b) => b.text() === 'Add Vikram')
    await add.trigger('click')
    await flushPromises()
    expect(addAiPost).toHaveBeenCalledWith('c1', 'researcher')
    expect(wrapper.find('input').exists()).toBe(true)
  })

  it('keeps Add Vikram off until his exam is passed', async () => {
    listPosts.mockResolvedValue({
      posts: [{ key: 'researcher', holder: null, offered_as_ai: false }],
    })
    const wrapper = await open()
    const add = wrapper.findAll('button').find((b) => b.text() === 'Add Vikram')
    expect(add.attributes('disabled')).toBeDefined()
    expect(wrapper.text()).toContain('For a person until its exam is passed.')
  })
})
