import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { addPeople } from '@/api/people.js'
import PeopleCard from '@/components/talk/PeopleCard.vue'
import { useOrgStore } from '@/stores/org.js'

vi.mock('@/api/people.js', () => ({ addPeople: vi.fn() }))

const row = (title, more = {}) => ({
  title,
  name: title,
  skills: [],
  problems: [],
  notes: [],
  ...more,
})
const card = (rows = [row('Tester'), row('Code reviewer')]) => ({
  group_id: 'g-1',
  department_id: null,
  rows,
  too_many: false,
  ready: true,
})

let pinia
function mountCard(props = {}) {
  return mount(PeopleCard, {
    props: { companyId: 'c-a', card: card(), ...props },
    global: { plugins: [PrimeVue, pinia] },
  })
}
const button = (wrapper, label) => wrapper.findAll('button').find((b) => b.text() === label)

beforeEach(() => {
  vi.resetAllMocks()
  pinia = createPinia()
  setActivePinia(pinia)
  const org = useOrgStore()
  org.graph = { company_id: 'c-a', departments: [{ id: 'd-1', name: 'Service' }], members: [] }
  org.load = vi.fn()
})

describe('PeopleCard', () => {
  it('adds nobody by looking, and says how many the button adds', () => {
    const wrapper = mountCard()

    expect(addPeople).not.toHaveBeenCalled()
    expect(button(wrapper, 'Add 2 people')).toBeTruthy()
  })

  it('sends what is on the card, with the number of the card and the chosen department', async () => {
    addPeople.mockResolvedValue({ people: [{ id: 'p1', name: 'Tester' }], already: false })
    const wrapper = mountCard()
    await wrapper.find('#pc-name-0').setValue('Ravi')
    await wrapper.find('#pc-skills-0').setValue('manual testing, api tests')
    await wrapper.find('#pc-department').setValue('d-1')

    await button(wrapper, 'Add 2 people').trigger('click')
    await flushPromises()

    expect(addPeople).toHaveBeenCalledWith('c-a', {
      group_id: 'g-1',
      department_id: 'd-1',
      people: [
        { title: 'Tester', name: 'Ravi', skills: ['manual testing', 'api tests'] },
        { title: 'Code reviewer', name: 'Code reviewer', skills: [] },
      ],
    })
    expect(wrapper.text()).toContain('Added: Tester')
    expect(wrapper.emitted('saved')).toHaveLength(1)
  })

  it('leaves a row out and the button follows', async () => {
    const wrapper = mountCard()

    await wrapper.findAll('button').find((b) => b.text() === 'Leave out').trigger('click')

    expect(button(wrapper, 'Add 1 person')).toBeTruthy()
  })

  it('cannot add a row without a job', async () => {
    const wrapper = mountCard()
    await wrapper.find('#pc-title-0').setValue('   ')

    expect(button(wrapper, 'Add 2 people').attributes('disabled')).toBeDefined()
  })

  it('shows an error and can be tried again', async () => {
    addPeople.mockRejectedValueOnce(new Error('Person 2: A job title is needed.'))
    const wrapper = mountCard()

    await button(wrapper, 'Add 2 people').trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('Person 2: A job title is needed.')
    expect(button(wrapper, 'Add 2 people').attributes('disabled')).toBeUndefined()
  })

  it('"Not right" takes the card away and saves nothing', async () => {
    const wrapper = mountCard()

    await button(wrapper, 'Not right').trigger('click')

    expect(wrapper.emitted('discard')).toHaveLength(1)
    expect(addPeople).not.toHaveBeenCalled()
  })

  it('shows a name with markup as text and never as a tag', () => {
    const wrapper = mountCard({
      card: card([row('Tester', { name: '<script>alert(1)</script>' })]),
    })
    expect(wrapper.find('script').exists()).toBe(false)
    const values = wrapper.findAll('input').map((i) => i.element.value)
    expect(values).toContain('<script>alert(1)</script>')
  })

  it('shows who was added when the card was used before, with no button', () => {
    const wrapper = mount(PeopleCard, {
      props: {
        companyId: 'c-a',
        card: {
          group_id: 'g-1',
          department_id: null,
          rows: [{ title: 'Tester', name: '', skills: [], problems: [], notes: [] }],
          too_many: false,
          ready: true,
          added: [{ id: 'm1', name: 'Meena' }],
        },
      },
      global: { plugins: [createPinia(), PrimeVue], stubs: { SkillPacks: true } },
    })
    expect(wrapper.text()).toContain('Added: Meena')
    expect(wrapper.findAll('button')).toEqual([])
  })
})
