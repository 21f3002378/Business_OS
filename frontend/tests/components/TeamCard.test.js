import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { addTeam } from '@/api/posts.js'
import TeamCard from '@/components/talk/TeamCard.vue'
import { useOrgStore } from '@/stores/org.js'

vi.mock('@/api/posts.js', () => ({ addTeam: vi.fn() }))

const row = (changes) => ({
  key: 'analyst',
  title: 'Analyst',
  name: 'Tara',
  kind: 'ai',
  person_only: false,
  does: 'Tells you the numbers.',
  credits_a_month: 9,
  starts: [],
  ...changes,
})
const card = (changes) => ({
  group_id: 'g1',
  rows: [row(), row({ key: 'marketing_lead', title: 'Marketing lead', kind: 'person', person_only: true, name: 'Marketing lead' })],
  ...changes,
})
const show = (found = card()) =>
  mount(TeamCard, { props: { companyId: 'c1', card: found }, global: { plugins: [PrimeVue] } })
const add = (wrapper) => wrapper.findAll('button').find((b) => b.text() === 'Add these')

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
  useOrgStore().load = vi.fn()
})

describe('the team card', () => {
  it('adds nobody by being shown', () => {
    const wrapper = show()
    expect(wrapper.text()).toContain('About 9 credits a month')
    expect(addTeam).not.toHaveBeenCalled()
  })

  it('sends only the ticked rows', async () => {
    addTeam.mockResolvedValue({ added: [{ id: 'm1', name: 'Marketing lead' }] })
    const wrapper = show()

    await wrapper.findAll('input[type="checkbox"]')[0].setValue(false)
    await add(wrapper).trigger('click')
    await flushPromises()

    expect(addTeam).toHaveBeenCalledWith('c1', {
      group_id: 'g1',
      rows: [
        {
          key: 'marketing_lead',
          kind: 'person',
          title: 'Marketing lead',
          name: 'Marketing lead',
          department_id: null,
          department_key: null,
        },
      ],
    })
    expect(wrapper.text()).toContain('Added: Marketing lead')
  })

  it('offers AI or person only where both are possible', () => {
    expect(show().findAll('select')).toHaveLength(1)
  })

  it('puts a free person in the department that the job points to, and adds it with them', async () => {
    addTeam.mockResolvedValue({ added: [{ id: 'm2', name: 'Meera' }] })
    const free = row({
      key: null,
      title: 'Receptionist',
      name: 'Meera',
      kind: 'person',
      person_only: true,
      department: { id: null, key: 'sales', name: 'Sales' },
      needs_department: false,
    })
    const wrapper = show({ group_id: 'g2', rows: [free] })

    expect(wrapper.text()).toContain('Sales (new)')
    await add(wrapper).trigger('click')
    await flushPromises()

    expect(addTeam.mock.calls[0][1].rows[0]).toMatchObject({
      department_id: null,
      department_key: 'sales',
    })
  })

  it('does not add a free person until a department is chosen', () => {
    const free = row({
      key: null,
      title: 'Helper',
      name: 'Sam',
      kind: 'person',
      person_only: true,
      department: null,
      needs_department: true,
    })
    const wrapper = show({ group_id: 'g3', rows: [free] })

    expect(wrapper.text()).toContain('Choose a department')
    expect(add(wrapper).element.disabled).toBe(true)
  })

  it('shows who was added after it is opened again', () => {
    const wrapper = show(card({ added: [{ id: 'm1', name: 'Tara' }] }))
    expect(wrapper.text()).toContain('Added: Tara')
    expect(add(wrapper)).toBeUndefined()
  })
})
