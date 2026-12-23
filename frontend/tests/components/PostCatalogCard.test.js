/** S45-10: one post of the catalog as a card; "Add" is the Team page's press. */
import { DOMWrapper, flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { getOrgGraph } from '@/api/companies.js'
import { addAiPost, listPosts, markPerson } from '@/api/posts.js'
import PostCatalogCard from '@/components/office/PostCatalogCard.vue'
import { useOrgStore } from '@/stores/org.js'

import { ORG_GRAPH } from '../helpers.js'

vi.mock('@/api/posts.js', () => ({ listPosts: vi.fn(), addAiPost: vi.fn(), markPerson: vi.fn() }))
vi.mock('@/api/companies.js', () => ({ getOrgGraph: vi.fn() }))

const ANALYST = {
  key: 'analyst',
  title: 'Analyst',
  name: 'Tara',
  department: 'inventory',
  does: 'Answers questions about the numbers.',
  must: false,
  holder: null,
  member_id: null,
  holder_name: null,
  person_only: false,
  offered_as_ai: true,
  tested: ['Passed 19 of 20 questions.'],
  credits_a_month: 12,
}
const EDITOR = {
  ...ANALYST,
  key: 'editor',
  title: 'Editor',
  name: 'Editor',
  department: 'marketing',
  does: 'Finishes the cuts by hand.',
  person_only: true,
  tested: [],
  credits_a_month: 0,
}

let wrapper
const body = () => new DOMWrapper(document.body)
const button = (label) => body().findAll('button').find((each) => each.text() === label)

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
  useOrgStore().graph = ORG_GRAPH
  getOrgGraph.mockResolvedValue(ORG_GRAPH)
  listPosts.mockResolvedValue({ posts: [ANALYST, EDITOR] })
})

afterEach(() => {
  wrapper?.unmount()
  document.body.innerHTML = ''
})

async function open(props = {}) {
  wrapper = mount(PostCatalogCard, {
    props: { companyId: 'c1', postKey: 'analyst', ...props },
    attachTo: document.body,
    global: { plugins: [PrimeVue] },
  })
  await flushPromises()
}

describe('PostCatalogCard', () => {
  it('shows what the post does, AI, its exam, its credits and its room', async () => {
    await open()
    const text = body().text()
    expect(text).toContain('Analyst')
    expect(text).toContain('Answers questions about the numbers.')
    expect(body().get('.badge').text()).toBe('AI')
    expect(text).toContain('Passed 19 of 20 questions.')
    expect(body().get('.credits b').text()).toBe('12')
    expect(text).toContain('Goes into the Inventory room.')
  })

  it('says the room is fixed when it was put on another one', async () => {
    await open({ target: { kind: 'room', id: 'd-prod', name: 'Production' } })
    expect(body().text()).toContain('This post works in Inventory, not in Production.')
  })

  it('adds the AI employee once, with the proposal it answers', async () => {
    addAiPost.mockResolvedValue({ ...ANALYST, holder: 'ai', holder_name: 'Tara' })
    await open({ proposalId: 'p7' })
    const add = button('Add')
    await add.trigger('click')
    await add.trigger('click')
    await flushPromises()
    expect(addAiPost).toHaveBeenCalledOnce()
    expect(addAiPost).toHaveBeenCalledWith('c1', 'analyst', undefined, 'p7')
    expect(body().text()).toContain('Added: Tara.')
    expect(wrapper.emitted('added')).toEqual([['analyst']])
    expect(getOrgGraph).toHaveBeenCalled()
  })

  it('asks the name of a person, and gets a room of its own when there is none', async () => {
    markPerson.mockResolvedValue({ ...EDITOR, holder: 'human', holder_name: 'Neha' })
    await open({ postKey: 'editor' })
    expect(body().get('.badge').text()).toBe('Person')
    expect(body().text()).toContain('It gets a room of its own when you add it.')
    expect(body().find('.credits').exists()).toBe(false)
    expect(button('Add').attributes('disabled')).toBeDefined()
    await body().get('input').setValue('Neha')
    await button('Add').trigger('click')
    await flushPromises()
    expect(markPerson).toHaveBeenCalledWith('c1', 'editor', 'Neha', undefined)
    expect(body().text()).toContain('Added: Neha.')
  })

  it('lets a person do an AI post', async () => {
    markPerson.mockResolvedValue({ ...ANALYST, holder: 'human', holder_name: 'Ravi' })
    await open()
    await button('A person does this').trigger('click')
    await body().get('input').setValue('Ravi')
    await button('Add').trigger('click')
    await flushPromises()
    expect(addAiPost).not.toHaveBeenCalled()
    expect(markPerson).toHaveBeenCalledWith('c1', 'analyst', 'Ravi', undefined)
  })

  it('keeps the post for a person until its exam is passed', async () => {
    listPosts.mockResolvedValue({ posts: [{ ...ANALYST, offered_as_ai: false }] })
    await open()
    expect(body().text()).toContain('For a person until its exam is passed.')
    expect(button('A person does this')).toBeUndefined()
    expect(body().get('.badge').text()).toBe('Person')
  })

  it('shows the problem when adding is refused', async () => {
    addAiPost.mockRejectedValue(new Error('Your plan has room for no more AI employees.'))
    await open()
    await button('Add').trigger('click')
    await flushPromises()
    expect(body().text()).toContain('Your plan has room for no more AI employees.')
  })
})
