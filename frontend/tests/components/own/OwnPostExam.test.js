import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import * as api from '@/api/ownPosts.js'
import { getTask } from '@/api/tasks.js'
import OwnPostExam from '@/components/control/own/OwnPostExam.vue'
import { useOwnPostsStore } from '@/stores/ownPosts.js'

import { FAILED, FORM, PASSED, ownCard } from '../../ownPosts.js'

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
vi.mock('@/api/tasks.js', () => ({ getTask: vi.fn() }))

let wrapper
let store

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
  store = useOwnPostsStore()
  store.companyId = 'c-sample'
  store.form = FORM
})
afterEach(() => {
  wrapper?.unmount()
  vi.useRealTimers()
})

async function show(card, props = {}) {
  store.card = card
  wrapper = mount(OwnPostExam, {
    props: { card: store.card, examples: 5, ...props },
    global: { plugins: [PrimeVue], stubs: { RouterLink: RouterLinkStub } },
  })
  await flushPromises()
}

const text = () => wrapper.text().replace(/\s+/g, ' ')
const button = (label) => wrapper.findAll('button').find((b) => b.text() === label)

describe('the test with the owner\'s examples', () => {
  it('shows the price before the press and asks once more', async () => {
    api.getExamPrice.mockResolvedValue({ credits: 10, line: 'This costs 10 credits. About a minute.' })
    await show(ownCard())
    expect(text()).toContain('This costs 10 credits. About a minute.')
    await button('Test with my examples').trigger('click')
    await flushPromises()
    expect(api.getExamPrice).toHaveBeenCalledWith('c-sample', 'own_1', 1)
    expect(api.startExam).not.toHaveBeenCalled()
    expect(button('Yes, test it')).toBeDefined()
  })

  it('starts one test, follows its task and shows the lines of the result', async () => {
    vi.useFakeTimers()
    api.getExamPrice.mockResolvedValue({ credits: 10, line: 'This costs 10 credits. About a minute.' })
    api.startExam.mockResolvedValue({ task_id: 't-exam', is_new: true })
    getTask.mockResolvedValueOnce({ id: 't-exam', status: 'running' })
    getTask.mockResolvedValueOnce({ id: 't-exam', status: 'done' })
    api.getOwnPost.mockResolvedValue(
      ownCard({ exam: PASSED, passed: true, exam_line: 'Passed: 5 of 5, 23 Dec', can_test: false, can_add: true }),
    )
    await show(ownCard())
    await button('Test with my examples').trigger('click')
    await flushPromises()
    await button('Yes, test it').trigger('click')
    await flushPromises()
    expect(text()).toContain('Testing... (about a minute)')
    await vi.advanceTimersByTimeAsync(2000)
    await flushPromises()

    expect(api.startExam).toHaveBeenCalledTimes(1)
    expect(getTask).toHaveBeenCalledWith('c-sample', 't-exam')
    await wrapper.setProps({ card: store.card })
    expect(text()).toContain('Passed: 5 of 5, 23 Dec')
    expect(text()).toContain('5 of 5 right')
    expect(text()).toContain('Example 5: right.')
    expect(button('Add as AI (on probation)')).toBeDefined()
  })

  it('offers Add only after a pass, and says "for a person" with Change it and Mark a person', async () => {
    await show(
      ownCard({
        exam: FAILED,
        exam_line: 'For a person until all your examples are right',
        can_test: false,
      }),
    )
    expect(text()).toContain('For a person until all your examples are right')
    expect(text()).toContain('Example 2: wrong: it sorted this as Order, you said Price question.')
    expect(button('Add as AI (on probation)')).toBeUndefined()
    expect(button('Use this version')).toBeUndefined()
    await button('Change it').trigger('click')
    expect(wrapper.emitted('change')).toHaveLength(1)
    expect(button('Mark a person')).toBeDefined()
  })

  it('adds a passed version on probation with one press', async () => {
    const added = ownCard({
      exam: PASSED,
      passed: true,
      state: 'probation',
      in_use_version: 1,
      member: { id: 'm-zara', name: 'Zara', kind: 'ai', status: 'probation' },
    })
    api.addOwnPost.mockResolvedValue(added)
    await show(ownCard({ exam: PASSED, passed: true, can_test: false, can_add: true }))
    await button('Add as AI (on probation)').trigger('click')
    await flushPromises()
    expect(api.addOwnPost).toHaveBeenCalledTimes(1)
    await wrapper.setProps({ card: store.card })
    expect(text()).toContain('Zara is added, on probation.')
    expect(wrapper.find('[data-probation]').text()).toContain('Zara is on probation.')
  })

  it('uses a passed version of a post that an AI holds', async () => {
    api.useOwnPostVersion.mockResolvedValue(ownCard({ version: 2, in_use_version: 2 }))
    await show(
      ownCard({
        version: 2,
        newest_version: 2,
        in_use_version: 1,
        exam: PASSED,
        passed: true,
        can_test: false,
        can_use: true,
        member: { id: 'm-zara', name: 'Zara', kind: 'ai', status: 'active' },
      }),
    )
    await button('Use this version').trigger('click')
    await flushPromises()
    expect(api.useOwnPostVersion).toHaveBeenCalledWith('c-sample', 'own_1', 2)
  })

  it('cannot be pressed with fewer than five examples, nor with changes not saved', async () => {
    await show(ownCard({ can_test: false }), { examples: 3 })
    expect(button('Test with my examples')).toBeUndefined()
    expect(text()).toContain('Write at least 5 examples, then Save.')
    expect(text()).toContain('You have 3 ready now.')

    wrapper.unmount()
    await show(ownCard(), { dirty: true })
    expect(button('Test with my examples').element.disabled).toBe(true)
  })
})
