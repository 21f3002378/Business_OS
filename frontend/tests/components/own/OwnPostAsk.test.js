import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { getOwnPost } from '@/api/ownPosts.js'
import { askForWork, getTask } from '@/api/tasks.js'
import OwnPostAsk from '@/components/control/own/OwnPostAsk.vue'
import OwnResult from '@/components/results/OwnResult.vue'
import { resultViewOf } from '@/components/results/index.js'
import { useOrgStore } from '@/stores/org.js'

import { member } from '../../helpers.js'
import { design, ownCard } from '../../ownPosts.js'

vi.mock('@/api/ownPosts.js', () => ({ getOwnPost: vi.fn() }))
vi.mock('@/api/tasks.js', () => ({ askForWork: vi.fn(), getTask: vi.fn() }))

let wrapper

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
  useOrgStore().graph = {
    company_id: 'c-sample',
    departments: [],
    members: [
      { ...member('ceo', 'Aditi', 'CEO', 'ai', 'd-lead', null), owner_contact: true },
      { ...member('zara', 'Zara', 'Instagram reply helper', 'ai', 'd-sup', 'ceo'), role_key: 'own_1' },
    ],
    edges: [],
  }
})
afterEach(() => {
  wrapper?.unmount()
  vi.useRealTimers()
})

async function show(card = ownCard({ in_use_version: 1, state: 'probation' })) {
  getOwnPost.mockResolvedValue(card)
  wrapper = mount(OwnPostAsk, {
    props: { companyId: 'c-sample', memberId: 'zara', postKey: 'own_1' },
    global: { plugins: [PrimeVue] },
  })
  await flushPromises()
}

const text = () => wrapper.text().replace(/\s+/g, ' ')
const button = (label) => wrapper.findAll('button').find((b) => b.text() === label)

describe('the desk of an own post', () => {
  it('asks the CEO to give it the message, never the post itself (D43)', async () => {
    vi.useFakeTimers()
    askForWork.mockResolvedValue({ id: 't-sort', title: 'Sort the message', status: 'ready' })
    getTask
      .mockResolvedValueOnce({
        id: 't-sort',
        title: 'Sort the message',
        status: 'done',
        version_line: 'Version 1 of your own post, tested with your 5 examples on 23 Dec',
        result: { headline: 'Sorted as other.', sort: 'other', sorted_as: 'Other', words: 'Pune', then_task_id: 't-reply' },
      })
      .mockResolvedValueOnce({
        id: 't-reply',
        title: 'Write the reply',
        status: 'done',
        version_line: 'Version 1 of your own post, tested with your 5 examples on 23 Dec',
        result: { headline: 'The text is written.', text: 'Yes, we ship to Pune in 3 to 5 days.' },
      })
    await show()

    // The reply follows the sort, so only the sort is offered
    expect(button('Ask for: Write the reply')).toBeUndefined()
    const ask = button('Ask Aditi to give it this')
    expect(ask.element.disabled).toBe(true)
    await wrapper.find('textarea').setValue('Do you ship to Pune?')
    await ask.trigger('click')
    await flushPromises()
    await vi.advanceTimersByTimeAsync(0)
    await flushPromises()

    expect(askForWork).toHaveBeenCalledWith('c-sample', {
      memberId: 'ceo',
      type: 'ab.sort.own_1_1',
      text: 'Do you ship to Pune?',
    })
    expect(text()).toContain('Version 1 of your own post, tested with your 5 examples on 23 Dec')
    expect(wrapper.find('.sorted').text()).toMatch(/^Sorted as:\s*Other$/)
    expect(text()).toContain('Yes, we ship to Pune in 3 to 5 days.')
    expect(button('Copy')).toBeDefined()
    expect(wrapper.emitted('asked')).toHaveLength(1)
  })

  it('reads the works of the version in use, and offers each that stands alone', async () => {
    const newer = ownCard({ version: 2, newest_version: 2, in_use_version: 1 })
    const inUse = ownCard({
      design: design({
        then: null,
        works: [
          design().works[0],
          { ability: 'ab.answer', title: 'Answer the question', settings: { longest: 80 } },
        ],
      }),
    })
    getOwnPost.mockResolvedValueOnce(newer).mockResolvedValueOnce(inUse)
    wrapper = mount(OwnPostAsk, {
      props: { companyId: 'c-sample', memberId: 'zara', postKey: 'own_1' },
      global: { plugins: [PrimeVue] },
    })
    await flushPromises()
    expect(getOwnPost).toHaveBeenLastCalledWith('c-sample', 'own_1', 1)
    expect(button('Ask for: Sort the message')).toBeDefined()
    expect(button('Ask for: Answer the question')).toBeDefined()
  })

  it('shows the result of an own post\'s work in the task drawer too', () => {
    expect(resultViewOf('ab.write.own_1_2')).toBe(OwnResult)
    expect(resultViewOf('ab.write.delivery')).toBeNull()
  })
})
