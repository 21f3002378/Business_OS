import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { answerProposal, getProposal, thisWasWrong } from '@/api/tasks.js'
import JobFeedback from '@/components/home/JobFeedback.vue'
import JobProposal from '@/components/home/JobProposal.vue'

vi.mock('@/api/tasks.js', () => ({
  thisWasWrong: vi.fn(),
  getProposal: vi.fn(),
  answerProposal: vi.fn(),
}))
vi.mock('@/components/office/JobCardEditor.vue', () => ({
  default: { props: ['memberId'], template: '<p>Job card editor of {{ memberId }}</p>' },
}))

let wrapper
let router
beforeEach(async () => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
  router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/', component: { template: '<p />' } }],
  })
  await router.push('/')
})
afterEach(() => wrapper?.unmount())

const button = (label) => wrapper.findAll('button').find((each) => each.text() === label)

describe('JobFeedback', () => {
  it('asks the CEO and opens the proposal task', async () => {
    thisWasWrong.mockResolvedValue({ mode: 'ai', task_id: 'p1', member_id: 'm', words: 'x' })
    wrapper = mount(JobFeedback, {
      props: { companyId: 'c', taskId: 't' },
      global: { plugins: [PrimeVue, router] },
    })

    await button('This was wrong').trigger('click')
    await wrapper.get('textarea').setValue('Too vague')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(thisWasWrong).toHaveBeenCalledWith('c', 't', 'Too vague')
    expect(router.currentRoute.value.query.task).toBe('p1')
  })

  it('opens the job card by hand when no AI may read', async () => {
    thisWasWrong.mockResolvedValue({ mode: 'by_hand', task_id: null, member_id: 'm', words: 'Too vague' })
    wrapper = mount(JobFeedback, {
      props: { companyId: 'c', taskId: 't' },
      global: { plugins: [PrimeVue, router] },
    })

    await button('This was wrong').trigger('click')
    await wrapper.get('textarea').setValue('Too vague')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(wrapper.text()).toContain('No AI may read this company')
    expect(wrapper.text()).toContain('“Too vague”')
    expect(wrapper.text()).toContain('Job card editor of m')
  })
})

describe('JobProposal', () => {
  const proposal = (answer = null) => ({
    member_id: 'm',
    member_name: 'Isha',
    words: 'Too vague',
    answer,
    changes: [
      { op: 'change_duty', number: 1, text: 'New words', before: 'Old words', reason: 'Vague' },
    ],
  })

  it('shows before and after, and changes nothing until the yes', async () => {
    getProposal.mockResolvedValue(proposal())
    answerProposal.mockResolvedValue({ applied: true })
    wrapper = mount(JobProposal, {
      props: { companyId: 'c', taskId: 'p' },
      global: { plugins: [PrimeVue, router] },
    })
    await flushPromises()

    expect(wrapper.text()).toContain('Before: “Old words”')
    expect(wrapper.text()).toContain('After: “New words”')
    expect(answerProposal).not.toHaveBeenCalled()

    getProposal.mockResolvedValue(proposal('yes'))
    await button('Yes, change the job card').trigger('click')
    await flushPromises()

    expect(answerProposal).toHaveBeenCalledWith('c', 'p', 'yes')
    expect(wrapper.text()).toContain('The job card has a new version')
    expect(button('No')).toBeUndefined()
  })
})
