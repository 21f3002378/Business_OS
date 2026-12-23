import { mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { describe, expect, it } from 'vitest'

import EnquiryCard from '@/components/clients/EnquiryCard.vue'

const enquiry = (more = {}) => ({
  id: 'e1',
  contact_id: 'c1',
  client: 'Our own teams',
  internal: false,
  text: 'Photos for the menu',
  received_on: '2026-12-20',
  created_at: '2026-12-20T10:00:00Z',
  stage: 'new',
  task_id: null,
  stuck: null,
  quote: null,
  order: null,
  messages: [],
  ...more,
})

const card = (more) =>
  mount(EnquiryCard, {
    props: { companyId: 'x', enquiry: enquiry(more), items: [], currency: 'INR', aiReads: true },
    global: { plugins: [PrimeVue, createPinia()] },
  })

describe('EnquiryCard', () => {
  it('shows an Internal chip for work that another team asked for', () => {
    expect(card({ internal: true }).text()).toContain('Internal')
  })

  it('says under the chip who asked and for which team (S45-12)', () => {
    const who = (name, team) => ({ member_id: 'm', name, title: null, team_id: 'd', team })
    const asked = {
      for_team: who('Riya', 'Shorts'),
      asked_by: who('Dev', 'Studio'),
      by_owner: false,
      known: true,
    }
    const text = card({ internal: true, asked }).text()
    expect(text).toContain('Asked by Dev (Studio) for the Shorts team')
    const unknown = { ...asked, asked_by: who(null, null), known: false }
    expect(card({ internal: true, asked: unknown }).text()).toContain(
      'Asked by another team for the Shorts team',
    )
  })

  it('shows no chip for a client from outside', () => {
    expect(card().text()).not.toContain('Internal')
  })
})
