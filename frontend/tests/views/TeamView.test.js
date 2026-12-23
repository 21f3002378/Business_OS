import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { listOwnPosts } from '@/api/ownPosts.js'
import { addAiPost, listPosts, removePost, tryPost } from '@/api/posts.js'
import { getTask } from '@/api/tasks.js'
import { useOrgStore } from '@/stores/org.js'
import { useTalkStore } from '@/stores/talk.js'
import { useSessionStore } from '@/stores/session.js'
import TeamView from '@/views/TeamView.vue'

import { ME } from '../helpers.js'
import { ownLine } from '../ownPosts.js'

vi.mock('@/api/posts.js', () => ({
  listPosts: vi.fn(),
  addAiPost: vi.fn(),
  markPerson: vi.fn(),
  removePost: vi.fn(),
  tryPost: vi.fn(),
}))

const post = (changes) => ({
  key: 'finance_manager',
  title: 'Finance Manager',
  name: 'Rohan',
  department: 'finance',
  does: 'Writes bills.',
  stops_without: ['Send a bill'],
  must: false,
  holder: null,
  member_id: null,
  holder_name: null,
  ...changes,
})
const CEO = post({
  key: 'ceo',
  title: 'CEO',
  must: true,
  holder: 'ai',
  holder_name: 'Aditi',
  stops_without: [],
})

vi.mock('@/api/tasks.js', () => ({ getTask: vi.fn() }))
vi.mock('@/api/ownPosts.js', () => ({ listOwnPosts: vi.fn() }))

let wrapper

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = ME.user
  session.memberships = ME.memberships
  listOwnPosts.mockResolvedValue({ posts: [] })
})
afterEach(() => wrapper?.unmount())

async function show() {
  const Empty = { template: '<div />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/control/team', name: 'team', component: Empty },
      { path: '/control/team/own/:key?', name: 'own-post', component: Empty },
    ],
  })
  await router.push('/control/team')
  wrapper = mount(TeamView, { global: { plugins: [PrimeVue, router] } })
  await flushPromises()
}
const button = (label) => wrapper.findAll('button').find((b) => b.text().includes(label))

describe('the team page', () => {
  it('marks an AI employee who is still on probation, like the office does', async () => {
    const companyId = useSessionStore().currentCompanyId
    useOrgStore().graph = {
      company_id: companyId,
      members: [{ id: 'm1', role_key: 'finance_manager', status: 'probation' }],
    }
    listPosts.mockResolvedValue({
      posts: [CEO, post({ holder: 'ai', holder_name: 'Rohan', member_id: 'm1' })],
    })
    await show()

    expect(wrapper.find('[data-post="finance_manager"]').text()).toContain('On probation')
    expect(wrapper.find('[data-post="ceo"]').text()).not.toContain('On probation')
  })

  it('shows the score of an exam, and offers a post that failed it only for a person', async () => {
    listPosts.mockResolvedValue({
      posts: [
        CEO,
        post({ tested: ['Fill an order: 20 of 20, 18 Dec'], offered_as_ai: true }),
        post({
          key: 'reception',
          title: 'Reception',
          name: 'Meera',
          tested: ['Fill an order: not tested yet'],
          offered_as_ai: false,
        }),
      ],
    })
    await show()

    const tested = wrapper.find('[data-post="finance_manager"]').text()
    expect(tested).toContain('Tested: Fill an order: 20 of 20, 18 Dec')
    expect(tested).not.toContain('For a person until')
    const untested = wrapper.find('[data-post="reception"]')
    expect(untested.text()).toContain('Fill an order: not tested yet')
    expect(untested.text()).toContain('For a person until its exam is passed.')
    expect(untested.findAll('button').find((b) => b.text().includes('as an AI employee')).element.disabled).toBe(true)
  })

  it('lists what the owner asked for and nobody can do yet', async () => {
    listPosts.mockResolvedValue({
      posts: [CEO],
      wishes: [{ text: 'video editing', on: '2026-12-17' }],
    })
    await show()

    expect(wrapper.text()).toContain('nobody can do them yet: video editing (17 Dec)')
    expect(wrapper.text()).toContain('Every such wish is noted.')
  })

  it('shows the result of a practice run again when the page is opened again', async () => {
    listPosts.mockResolvedValue({ posts: [CEO, post()] })
    tryPost.mockResolvedValue({ task_id: 't1' })
    getTask.mockResolvedValue({ status: 'done', result: { headline: 'It would send 3 bills.' } })
    await show()
    await button('Try it first').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('It would send 3 bills.')
    wrapper.unmount()

    await show()

    expect(wrapper.text()).toContain('It would send 3 bills.')
    expect(wrapper.text()).toContain('tried at')
  })

  it('has no button for the CEO and says what waits for an empty post', async () => {
    listPosts.mockResolvedValue({ posts: [CEO, post()] })
    await show()

    expect(wrapper.find('[data-post="ceo"] button').exists()).toBe(false)
    expect(wrapper.text()).toContain('Waiting for this post: Send a bill.')
  })

  it('offers only a person for a post that an AI employee cannot hold', async () => {
    listPosts.mockResolvedValue({
      posts: [CEO, post({ key: 'tester', title: 'Tester', person_only: true, stops_without: [] })],
    })
    await show()

    const buttons = wrapper.find('[data-post="tester"]').findAll('button')
    expect(buttons.map((each) => each.text())).toEqual(['Add the person'])
  })

  it('adds an AI employee and reads the team again', async () => {
    listPosts
      .mockResolvedValueOnce({ posts: [CEO, post()] })
      .mockResolvedValueOnce({ posts: [CEO, post({ holder: 'ai', holder_name: 'Rohan' })] })
    addAiPost.mockResolvedValue({})
    await show()

    await button('Add Rohan').trigger('click')
    await flushPromises()

    expect(addAiPost).toHaveBeenCalledOnce()
    expect(wrapper.text()).toContain('AI employee: Rohan')
  })

  it('takes a post away', async () => {
    listPosts.mockResolvedValue({ posts: [CEO, post({ holder: 'ai', holder_name: 'Rohan' })] })
    removePost.mockResolvedValue({})
    await show()

    await button('Take away').trigger('click')
    await button('Yes, take away').trigger('click')
    await flushPromises()

    expect(removePost).toHaveBeenCalledOnce()
  })
})

describe('the catalog', () => {
  it('finds a post by a word and by a filter', async () => {
    listPosts.mockResolvedValue({
      posts: [CEO, post(), post({ key: 'tester', title: 'Tester', person_only: true })],
    })
    await show()

    await wrapper.find('input[aria-label="Search the posts"]').setValue('test')
    expect(wrapper.findAll('[data-post]').map((each) => each.attributes('data-post'))).toEqual([
      'tester',
    ])
    await wrapper.find('input[aria-label="Search the posts"]').setValue('')
    await button('Not added yet').trigger('click')
    expect(wrapper.find('[data-post="ceo"]').exists()).toBe(false)
  })

  it('says what a post costs a month', async () => {
    listPosts.mockResolvedValue({ posts: [post({ credits_a_month: 9, works: ['Every Monday'] })] })
    await show()

    expect(wrapper.text()).toContain('About 9 credits a month')
    expect(wrapper.text()).toContain('Every Monday')
  })

  it('shows what the practice run found', async () => {
    listPosts.mockResolvedValue({ posts: [post()] })
    tryPost.mockResolvedValue({ task_id: 't1' })
    getTask.mockResolvedValue({ status: 'done', result: { headline: 'Two bills are late.' } })
    await show()

    await button('Try it first').trigger('click')
    await flushPromises()

    expect(tryPost).toHaveBeenCalledWith('c-sample', 'finance_manager')
    expect(wrapper.text()).toContain('Two bills are late.')
    expect(addAiPost).not.toHaveBeenCalled()
  })

  it('sends a goal to the CEO and adds nobody', async () => {
    listPosts.mockResolvedValue({ posts: [post()] })
    await show()

    await wrapper.find('#team-goal').setValue('I want to sell online')
    await wrapper.find('form.goal').trigger('submit')

    expect(useTalkStore().outbox).toBe('I want to sell online')
    expect(useTalkStore().open).toBe(true)
    expect(addAiPost).not.toHaveBeenCalled()
  })

  it('shows the owner his own posts in their own part, with Open and one button to make one', async () => {
    listPosts.mockResolvedValue({
      posts: [CEO, post(), post({ key: 'own_1', title: 'Instagram reply helper', own: true, version: 1 })],
    })
    listOwnPosts.mockResolvedValue({
      posts: [ownLine({ exam_line: 'Passed: 5 of 5, 23 Dec', state: 'probation', state_label: 'On probation', holder: 'ai', holder_name: 'Zara' })],
    })
    await show()

    const own = wrapper.find('[data-own-post="own_1"]')
    expect(own.text()).toContain('Instagram reply helper')
    expect(own.text()).toContain('On probation')
    expect(own.text()).toContain('Passed: 5 of 5, 23 Dec')
    expect(own.text()).toContain('AI employee: Zara')
    expect(own.find('a').attributes('href')).toBe('/control/team/own/own_1')
    expect(wrapper.findAll('a').some((a) => a.text() === 'Make your own post')).toBe(true)
    // Not twice: the list of posts below leaves it out
    expect(wrapper.find('[data-post="own_1"]').exists()).toBe(false)
    expect(wrapper.find('[data-post="finance_manager"]').exists()).toBe(true)
  })

  it('never shows the part of own posts to staff', async () => {
    useSessionStore().selectedCompanyId = 'c-real'
    listPosts.mockResolvedValue({ posts: [CEO] })
    await show()
    expect(wrapper.text()).not.toContain('Your own posts')
    expect(listOwnPosts).not.toHaveBeenCalled()
  })
})
