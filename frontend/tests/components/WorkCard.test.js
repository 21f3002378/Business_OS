import { mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { describe, expect, it, vi } from 'vitest'

import WorkCard from '@/components/people/WorkCard.vue'

vi.mock('@/api/people.js', () => ({ takeStep: vi.fn() }))

const work = (more = {}) => ({
  id: 'w1',
  title: 'Try it',
  status: 'given',
  person_name: 'Tester',
  notes: [],
  may: ['start', 'hand_in'],
  by_owner: false,
  ...more,
})
const show = (w) =>
  mount(WorkCard, { props: { companyId: 'c1', work: w }, global: { plugins: [PrimeVue] } })

describe('a piece of work for a person', () => {
  it('says "you do this now" when nobody has the post yet', () => {
    expect(show(work({ by_owner: true })).text()).toContain('Nobody has this post yet. You do this now.')
  })

  it('says nothing of it for a person with a login', () => {
    expect(show(work()).text()).not.toContain('You do this now')
  })

  it('shows the last day, and "Late" when it is past', () => {
    const text = show(work({ due_on: '2026-12-10', late: true })).text()

    expect(text).toContain('By ')
    expect(text).toContain('Late')
    expect(show(work({ due_on: '2026-12-30', late: false })).text()).not.toContain('Late')
  })
})
