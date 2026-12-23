/** S45-07, S45-10: a team of the catalog as HR's card, with ticks, needs, and "Add these" once. */
import { DOMWrapper, flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { getOrgGraph } from '@/api/companies.js'
import { firstWeekOf, setUpTeam, teamCard } from '@/api/teams.js'
import TeamCatalogCard from '@/components/office/TeamCatalogCard.vue'
import { useOrgStore } from '@/stores/org.js'

import { ORG_GRAPH } from '../helpers.js'

vi.mock('@/api/teams.js', () => ({ teamCard: vi.fn(), setUpTeam: vi.fn(), firstWeekOf: vi.fn() }))
vi.mock('@/api/companies.js', () => ({ getOrgGraph: vi.fn() }))

const row = (key, title, changes = {}) => ({
  key,
  title,
  name: title,
  kind: 'ai',
  person_only: false,
  offered_as_ai: true,
  tested: [],
  credits_a_month: 0,
  does: '',
  required: false,
  ticked: false,
  ...changes,
})

const SUPPORT = {
  group_id: '7f9c0a52-2f43-4c1e-9a0b-0a3c4b5d6e7f',
  team: {
    key: 'support',
    version: 1,
    title: 'Support team',
    about: 'Answers customers, and hands over what needs a person.',
    department: 'customer_support',
    department_there: false,
  },
  set_up: false,
  rows: [
    row('support_agent', 'Support agent', {
      required: true,
      ticked: true,
      does: 'Answers questions from customers.',
      tested: ['Passed 19 of 20 questions.'],
      credits_a_month: 120,
    }),
    row('support_person', 'Support person', { kind: 'person', person_only: true }),
  ],
  held: [{ key: 'support_lead', title: 'Support lead', holder: 'human', holder_name: 'Ravi' }],
  workflows: [
    {
      key: 'answer',
      title: 'Answer a customer',
      installed: false,
      enabled: false,
      says: 'On when the team is added.',
    },
  ],
  rules: [
    {
      key: 'support_agent.morning',
      label: 'Every morning: open questions',
      present: true,
      enabled: false,
      off_by_owner: true,
      says: 'You switched it off before: it will be switched on again.',
    },
    {
      key: 'support_agent.later',
      label: null,
      present: false,
      enabled: false,
      off_by_owner: false,
      says: 'Will run by itself.',
    },
  ],
  needs: [{ kind: 'pack', key: 'client_work', met: true, reason: null }],
  needs_met: true,
  missing_need: null,
  credits_a_month: 120,
  by: 'Pooja',
}
const REASON = 'No machine has been seen that can render videos. See Control, Machines.'
const STUDIO = {
  ...SUPPORT,
  team: { ...SUPPORT.team, key: 'studio', title: 'Studio team' },
  needs_met: false,
  missing_need: REASON,
  needs: [{ kind: 'machine', key: 'render', met: false, reason: REASON }],
  by: null,
}
const DONE = {
  team: 'support',
  group_id: SUPPORT.group_id,
  member_ids: ['m1'],
  posts: ['support_agent'],
  workflows: ['answer'],
  rules: ['support_agent.morning'],
  again: false,
  first_week_by: 'Pooja',
}

let wrapper
const body = () => new DOMWrapper(document.body)
const button = (label) => body().findAll('button').find((each) => each.text() === label)

beforeEach(() => {
  vi.resetAllMocks()
  vi.useFakeTimers({ shouldAdvanceTime: true })
  setActivePinia(createPinia())
  getOrgGraph.mockResolvedValue(ORG_GRAPH)
  teamCard.mockImplementation(async (companyId, key) => (key === 'studio' ? STUDIO : SUPPORT))
})

afterEach(() => {
  wrapper?.unmount()
  vi.useRealTimers()
  document.body.innerHTML = ''
})

async function open(props = {}) {
  wrapper = mount(TeamCatalogCard, {
    props: { companyId: 'c1', teamKey: 'support', ...props },
    attachTo: document.body,
    global: { plugins: [PrimeVue] },
  })
  await flushPromises()
}

describe('TeamCatalogCard', () => {
  it('shows what the team does, its posts with the required ones ticked, and its credits', async () => {
    await open()
    expect(teamCard).toHaveBeenCalledWith('c1', 'support')
    const text = body().text()
    expect(text).toContain('Support team')
    expect(text).toContain('Answers customers')
    expect(text).toContain('This team gets a room of its own when you add it.')
    expect(body().get('.credits b').text()).toBe('120')
    const ticks = body().findAll('.rows input[type="checkbox"]')
    expect(ticks.map((each) => each.element.checked)).toEqual([true, false])
    expect(text).toContain('Answers questions from customers.')
    expect(text).toContain('Passed 19 of 20 questions.')
    expect(text).toContain('Support lead: already here (Ravi).')
    expect(text).toContain('Made by Pooja, HR, from the catalog.')
  })

  it('says what runs by itself after this, in the words of code, and names a rule switched off', async () => {
    await open()
    const text = body().text()
    expect(text).toContain('Answer a customer')
    expect(text).toContain('On when the team is added.')
    expect(text).toContain('Every morning: open questions')
    expect(text).toContain('You switched it off before: it will be switched on again.')
    expect(text).not.toContain('Will run by itself.')
    expect(text).toContain('Everything it needs is there.')
  })

  it('waits for a tick when the team is not set up yet', async () => {
    await open()
    await body().get('.rows input[type="checkbox"]').setValue(false)
    const add = button('Add these')
    expect(add.attributes('disabled')).toBeDefined()
    await add.trigger('click')
    expect(setUpTeam).not.toHaveBeenCalled()
  })

  it('keeps "Add these" off with the reason when a need is missing', async () => {
    await open({ teamKey: 'studio' })
    expect(body().text()).toContain(REASON)
    const add = button('Add these')
    expect(add.attributes('disabled')).toBeDefined()
    expect(add.attributes('aria-describedby')).toBeTruthy()
    await add.trigger('click')
    expect(setUpTeam).not.toHaveBeenCalled()
  })

  it('sets the team up once, then shows the first-week list when it is written', async () => {
    setUpTeam.mockResolvedValue(DONE)
    firstWeekOf
      .mockResolvedValueOnce({ team: 'support', state: 'writing', text: null, plain: null, says: 'Pooja is writing the first-week list.' })
      .mockResolvedValueOnce({ team: 'support', state: 'writing', text: null, plain: null, says: 'Pooja is writing the first-week list.' })
      .mockResolvedValueOnce({
        team: 'support',
        state: 'written',
        text: 'Kavya answers the first questions. Every result waits for your OK at first.',
        plain: false,
        says: null,
      })
    await open({ target: { kind: 'room', id: 'd-inv', name: 'Inventory' }, proposalId: 'p1' })
    const add = button('Add these')
    await add.trigger('click')
    await add.trigger('click')
    await flushPromises()

    expect(setUpTeam).toHaveBeenCalledOnce()
    expect(setUpTeam).toHaveBeenCalledWith('c1', 'support', {
      group_id: SUPPORT.group_id,
      rows: [{ key: 'support_agent', kind: 'ai', name: '' }],
      proposal_id: 'p1',
    })
    expect(wrapper.emitted('added')).toEqual([['support']])
    expect(getOrgGraph).toHaveBeenCalled()

    expect(body().text()).toContain('Set up.')
    expect(body().text()).toContain('Added: Support agent.')
    expect(body().text()).toContain('Now on: Answer a customer.')
    expect(body().text()).toContain('Pooja is writing the first-week list.')
    await vi.advanceTimersByTimeAsync(2000)
    await flushPromises()
    expect(body().text()).toContain('Pooja is writing')
    await vi.advanceTimersByTimeAsync(2000)
    await flushPromises()
    expect(body().text()).toContain('The first week')
    expect(body().findAll('.first-week li').map((li) => li.text())).toEqual([
      'Kavya answers the first questions.',
      'Every result waits for your OK at first.',
    ])
    expect(firstWeekOf).toHaveBeenCalledWith('c1', 'support')
    expect(button('Add these')).toBeUndefined()
  })

  it('shows the plain list of code at once when nobody holds HR', async () => {
    setUpTeam.mockResolvedValue({ ...DONE, workflows: [], first_week_by: null })
    firstWeekOf.mockResolvedValue({
      team: 'support',
      state: 'written',
      text: 'New in the Support team: Support agent.',
      plain: true,
      says: null,
    })
    await open()
    await button('Add these').trigger('click')
    await flushPromises()
    expect(firstWeekOf).toHaveBeenCalledOnce()
    expect(body().text()).toContain('New in the Support team: Support agent.')
  })

  it('sends a person row when the owner chooses a person', async () => {
    setUpTeam.mockResolvedValue(DONE)
    firstWeekOf.mockResolvedValue({ team: 'support', state: 'none', text: null, plain: null, says: null })
    await open()
    await body().get('.kind select').setValue('person')
    await body().findAll('.rows input[type="checkbox"]')[1].setValue(true)
    await button('Add these').trigger('click')
    await flushPromises()
    expect(setUpTeam.mock.calls[0][2].rows).toEqual([
      { key: 'support_agent', kind: 'person', name: '' },
      { key: 'support_person', kind: 'person', name: '' },
    ])
  })

  it('says where the team works when it was put on another room', async () => {
    useOrgStore().graph = {
      ...ORG_GRAPH,
      departments: [
        ...ORG_GRAPH.departments,
        { id: 'd-sup', key: 'customer_support', name: 'Support', parent_id: 'd-lead', sort_order: 3 },
      ],
    }
    await open({ target: { kind: 'room', id: 'd-inv', name: 'Inventory' } })
    expect(body().text()).toContain('Posts of this team work in Support.')
  })

  it('shows the problem when the setup is refused, and closes on its close button', async () => {
    setUpTeam.mockRejectedValue(new Error('Tick at least one post of this team.'))
    await open()
    await button('Add these').trigger('click')
    await flushPromises()
    expect(body().text()).toContain('Tick at least one post of this team.')
    await body().get('[aria-label="Close the team card"]').trigger('click')
    expect(wrapper.emitted('close')).toHaveLength(1)
  })

  it('is closed without a team', async () => {
    await open({ teamKey: null })
    expect(teamCard).not.toHaveBeenCalled()
    expect(body().find('.p-dialog').exists()).toBe(false)
  })
})
