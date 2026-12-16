import { mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { describe, expect, it } from 'vitest'

import ProposalForm from '@/components/builder/ProposalForm.vue'

import { PROPOSAL } from '../../plans.js'

const TERMS = { version: 1, service: 'Claude', company: 'Anthropic', promises: ['Deleted in 30 days.'] }

function show(more = {}) {
  sessionStorage.clear()
  localStorage.clear()
  return mount(ProposalForm, {
    props: {
      plan: {
        company_id: `c-${Math.random()}`,
        proposal: { ...PROPOSAL, company_name: 'Meera’s Pottery' },
        ai_question: false,
        ai_terms: null,
        ...more,
      },
    },
    global: { plugins: [PrimeVue] },
  })
}
const button = (wrapper, label) => wrapper.findAll('button').find((b) => b.text() === label)

describe('your team in the proposal', () => {
  it('lets the owner leave a post empty and sends it', async () => {
    const wrapper = show()
    await button(wrapper, 'Not now').trigger('click')
    await wrapper.find('form').trigger('submit')

    const [chosen] = wrapper.emitted('create')[0]
    expect(Object.values(chosen.posts)).toEqual(['none'])
  })

  it('waits for the answer about the AI before it creates a real company', async () => {
    const wrapper = show({ ai_question: true, ai_terms: TERMS })
    await wrapper.find('form').trigger('submit')
    expect(wrapper.emitted('create')).toBeUndefined()
    expect(wrapper.text()).toContain('Say whether the AI may read this company.')

    await button(wrapper, 'No, not now').trigger('click')
    await wrapper.find('form').trigger('submit')
    expect(wrapper.emitted('create')[0][0].ai_reads).toBe(false)
  })
})
