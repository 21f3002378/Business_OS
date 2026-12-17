import { mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { describe, expect, it } from 'vitest'

import QuestionsForm from '@/components/builder/QuestionsForm.vue'

const QUESTIONS = [
  { key: 'line:makes', group: 'line', text: 'You make things', answer: null, lines: [] },
  { key: 'line:studio', group: 'line', text: 'You edit for clients', answer: null, lines: [] },
  { key: 'department:inventory', group: 'department', text: 'Stock?', answer: null, lines: ['makes'] },
  { key: 'department:marketing', group: 'department', text: 'Posts?', answer: null, lines: [] },
]

function show(by_hand = true) {
  sessionStorage.clear()
  return mount(QuestionsForm, {
    props: { plan: { company_id: `c-${Math.random()}`, by_hand, questions: QUESTIONS } },
    global: { plugins: [PrimeVue] },
  })
}

describe('questions by hand', () => {
  it('shows a question only when a kind of business it fits is ticked', async () => {
    const wrapper = show()
    expect(wrapper.text()).toContain('Posts?')
    expect(wrapper.text()).not.toContain('Stock?')
    await wrapper.find('input[type=checkbox]').setValue(true)
    expect(wrapper.text()).toContain('Stock?')
  })

  it('sends no answer for a question that is hidden', async () => {
    const wrapper = show()
    const boxes = wrapper.findAll('input[type=checkbox]')
    await boxes[1].setValue(true)
    await wrapper.find('form').trigger('submit')
    const [answers] = wrapper.emitted('answered')[0]
    expect(Object.keys(answers)).not.toContain('department:inventory')
    expect(answers['line:studio']).toBe(true)
  })

  it('does not hide anything when an AI read the text', () => {
    expect(show(false).text()).toContain('Stock?')
  })
})
