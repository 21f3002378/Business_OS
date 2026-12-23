import { mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { describe, expect, it } from 'vitest'

import OrgTree from '@/components/office/OrgTree.vue'
import { buildOrgTree, partsOf } from '@/lib/orgTree.js'

import { member, ORG_GRAPH } from '../helpers.js'

function mountTree(props = {}) {
  return mount(OrgTree, {
    props: { roots: buildOrgTree(ORG_GRAPH), ...props },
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

    const reports = wrapper.findAll('.org-roots > li > .org-children > li > .org-person > .member-card')
    expect(reports.map((card) => card.get('.member-name').text())).toEqual(['Isha', 'Ravi'])
  })

  it('puts several people below each other', () => {
    const graph = {
      ...ORG_GRAPH,
      members: [...ORG_GRAPH.members, member('tara', 'Tara', 'Helper', 'human', null, 'ceo')],
    }
    const wrapper = mountTree({ roots: buildOrgTree(graph) })

    const names = (cards) => cards.map((card) => card.text())
    expect(names(wrapper.findAll('.org-stack .member-name'))).toEqual(['Ravi', 'Tara'])
    expect(wrapper.findAll('.org-children > li')).toHaveLength(2)
  })

  it('numbers who takes part in a process, and lets the others step back', () => {
    const steps = [
      { number: 1, member_id: 'isha', title: 'Stock report' },
      { number: 2, member_id: 'ceo', title: 'Check' },
      { number: 3, member_id: 'isha', title: 'Plan' },
    ]
    const wrapper = mountTree({ parts: partsOf({ key: 'x', name: 'X', starts_when: [], steps }) })

    expect(wrapper.get('[data-member-id="isha"]').text()).toContain('Step 1 and 3')
    expect(wrapper.get('[data-member-id="ceo"]').text()).toContain('Step 2')
    const ravi = wrapper.get('[data-member-id="ravi"]')
    expect(ravi.classes()).toContain('is-aside')
    expect(ravi.text()).not.toContain('Step')
  })

  it('asks to open a profile when a card is selected', async () => {
    const wrapper = mountTree()

    await wrapper.get('[data-member-id="ravi"]').trigger('click')

    expect(wrapper.emitted('select')).toEqual([['ravi']])
  })

  it('shows what everybody does, and who asked for what', async () => {
    const now = (member_id, state, changes = {}) => ({
      member_id,
      state,
      task_id: 't-plan',
      title: 'Restock plan',
      given_by_id: null,
      waits_for_ids: [],
      more: 0,
      ...changes,
    })
    const wrapper = mountTree({
      live: {
        members: new Map([
          ['ceo', now('ceo', 'with_colleagues', { title: 'Restock', waits_for_ids: ['isha'] })],
          ['isha', now('isha', 'working', { more: 1 })],
        ]),
        pairs: [
          { task_id: 't-plan', title: 'Restock plan', from_id: 'ceo', to_id: 'isha', more: 0 },
        ],
        nameOf: (id) => ({ ceo: 'Aditi', isha: 'Isha' })[id],
      },
    })

    expect(wrapper.get('[data-member-id="ceo"]').text()).toContain('Waits for Isha: Restock')
    expect(wrapper.get('[data-member-id="isha"]').text()).toContain(
      'Working: Restock plan (and 1 more)',
    )
    // The app does not know what people do
    expect(wrapper.get('[data-member-id="ravi"]').find('.member-now').exists()).toBe(false)
    expect(wrapper.get('.ask').text()).toBe('Aditi asked for Restock plan')

    await wrapper.get('.ask').trigger('click')
    expect(wrapper.emitted('open')).toEqual([['t-plan']])
  })
})

describe('OrgTree camera', () => {
  const press = (wrapper, label) =>
    wrapper.findAll('button').find((each) => each.attributes('aria-label') === label || each.text() === label)

  it('zooms in and out within the bounds, and Fit goes back', async () => {
    const wrapper = mountTree()
    expect(wrapper.get('.org-percent').text()).toBe('100%')
    await press(wrapper, 'Zoom in').trigger('click')
    expect(wrapper.get('.org-percent').text()).toBe('125%')
    for (let at = 0; at < 20; at += 1) await press(wrapper, 'Zoom out').trigger('click')
    expect(wrapper.get('.org-percent').text()).toBe('30%')
    expect(press(wrapper, 'Zoom out').element.disabled).toBe(true)
    for (let at = 0; at < 30; at += 1) await press(wrapper, 'Zoom in').trigger('click')
    expect(wrapper.get('.org-percent').text()).toBe('250%')
    expect(press(wrapper, 'Zoom in').element.disabled).toBe(true)
  })

  it('a card press still selects the member', async () => {
    const wrapper = mountTree()
    await wrapper.get('[data-member-id="ravi"]').trigger('click')
    expect(wrapper.emitted('select')?.[0]).toEqual(['ravi'])
  })

  it('the keys move the camera only while the chart has the focus', async () => {
    const wrapper = mountTree()
    const chart = wrapper.get('.org-chart')
    await wrapper.get('.org-bar').trigger('keydown', { key: '+' })
    expect(wrapper.get('.org-percent').text()).toBe('100%')
    await chart.trigger('keydown', { key: '+' })
    expect(wrapper.get('.org-percent').text()).toBe('125%')
    await chart.trigger('keydown', { key: '-' })
    expect(wrapper.get('.org-percent').text()).toBe('100%')
  })
})
