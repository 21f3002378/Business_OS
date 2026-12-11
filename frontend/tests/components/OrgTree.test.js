import { mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { describe, expect, it } from 'vitest'

import OrgTree from '@/components/OrgTree.vue'
import { buildOrgTree } from '@/lib/orgTree.js'

import { ORG_GRAPH } from '../helpers.js'

function mountTree() {
  return mount(OrgTree, {
    props: { roots: buildOrgTree(ORG_GRAPH) },
    global: { plugins: [PrimeVue] },
  })
}

describe('OrgTree', () => {
  it('shows each member with an AI or Human tag and their department', () => {
    const wrapper = mountTree()

    const ceo = wrapper.get('[data-member-id="ceo"]')
    expect(ceo.text()).toContain('Aditi')
    expect(ceo.text()).toContain('CEO')
    expect(ceo.text()).toContain('AI')
    expect(ceo.text()).toContain('Leadership')

    const ravi = wrapper.get('[data-member-id="ravi"]')
    expect(ravi.text()).toContain('Production Lead')
    expect(ravi.text()).toContain('Human')
    expect(ravi.text()).toContain('Production')
  })

  it('draws reports under their manager', () => {
    const wrapper = mountTree()

    const reports = wrapper.findAll('.org-roots > li > .org-children > li > .member-card')
    expect(reports.map((card) => card.get('.member-name').text())).toEqual(['Isha', 'Ravi'])
  })

  it('asks to open a profile when a card is selected', async () => {
    const wrapper = mountTree()

    await wrapper.get('[data-member-id="ravi"]').trigger('click')

    expect(wrapper.emitted('select')).toEqual([['ravi']])
  })
})
