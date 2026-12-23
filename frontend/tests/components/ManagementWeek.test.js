/** S45-06: the CEO's cards of the weekly look, their one main button, Not now, Later, Look now. */
import { DOMWrapper, flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ApiError } from '@/api/client.js'
import { getOrgGraph } from '@/api/companies.js'
import {
  doProposal,
  later,
  listProposals,
  lookNow,
  notNow,
  startWeeklyLook,
} from '@/api/management.js'
import { teamCard } from '@/api/teams.js'
import ManagementWeek from '@/components/results/ManagementWeek.vue'
import { resultViews } from '@/components/results/index.js'
import { useOrgStore } from '@/stores/org.js'
import { useSessionStore } from '@/stores/session.js'

import { ME, ORG_GRAPH } from '../helpers.js'

// The CEO is the one the owner talks to
const GRAPH = {
  ...ORG_GRAPH,
  members: ORG_GRAPH.members.map((each) =>
    each.id === 'ceo' ? { ...each, owner_contact: true } : each,
  ),
}

vi.mock('@/api/management.js', () => ({
  listProposals: vi.fn(),
  doProposal: vi.fn(),
  notNow: vi.fn(),
  later: vi.fn(),
  lookNow: vi.fn(),
  startWeeklyLook: vi.fn(),
}))
vi.mock('@/api/companies.js', () => ({ getOrgGraph: vi.fn() }))
vi.mock('@/api/teams.js', () => ({ teamCard: vi.fn(), setUpTeam: vi.fn(), firstWeekOf: vi.fn() }))
vi.mock('@/api/posts.js', () => ({ listPosts: vi.fn(), addAiPost: vi.fn(), markPerson: vi.fn() }))

const card = (id, changes = {}) => ({
  id,
  kind: 'switch_on',
  target: 'sales.follow_up',
  title: 'Switch on the follow-up of open quotes',
  reasons: ['4 quotes waited more than 3 days this week.'],
  credits_a_month: null,
  value: null,
  by_code: false,
  week_of: '2026-12-21',
  state: 'open',
  later: false,
  button: 'Switch it on',
  opens: null,
  created_at: '2026-12-21T04:30:00Z',
  ...changes,
})

const TEAM = card('p1', {
  kind: 'add_team',
  target: 'social_media',
  title: 'Add the social media team',
  reasons: ['12 enquiries came from Instagram in 4 weeks.', 'Nobody posts for the studio.'],
  credits_a_month: 240,
  button: 'Add the social media team',
  opens: 'team',
})
const SWITCH = card('p2')
const SETTING = card('p3', {
  kind: 'change_setting',
  target: 'studio.round_days',
  title: 'Give changes 5 days',
  value: { before: 3, after: 5 },
  button: 'Change it to 5 days',
})

const RESULT = {
  headline: '3 proposals this week.',
  proposal_ids: ['p1', 'p2', 'p3'],
  by_code: false,
  week_of: '2026-12-21',
  health: [{ team: 'Sales', lines: ['2 enquiries waited more than a day.'] }],
  numbers: ['Money in this week: 3 payments.'],
}

let wrapper
let router
const body = () => new DOMWrapper(document.body)
const text = () => body().text().replace(/\s+/g, ' ')
const buttons = (label) => body().findAll('button').filter((each) => each.text() === label)
const button = (label) => buttons(label)[0]

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = ME.user
  session.memberships = ME.memberships
  getOrgGraph.mockResolvedValue(GRAPH)
  listProposals.mockResolvedValue({ proposals: [TEAM, SWITCH, SETTING], has_weekly_look: true })
})

afterEach(() => {
  wrapper?.unmount()
  document.body.innerHTML = ''
})

async function show(result = RESULT) {
  await useOrgStore().load('c-sample')
  router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/', component: { template: '<div />' } }],
  })
  await router.push('/')
  wrapper = mount(ManagementWeek, {
    props: { result },
    attachTo: document.body,
    global: { plugins: [PrimeVue, router] },
  })
  await flushPromises()
}

describe('the weekly look', () => {
  it('is the result view of the look', () => {
    expect(resultViews['org.manage']).toBe(ManagementWeek)
  })

  it('shows each card with its reasons, its numbers and one main button', async () => {
    await show()
    expect(listProposals).toHaveBeenCalledWith('c-sample')
    const cards = body().findAll('article')
    expect(cards).toHaveLength(3)

    const first = cards[0].text().replace(/\s+/g, ' ')
    expect(first).toContain('Add the social media team')
    expect(first).toContain('Why:')
    expect(first).toContain('12 enquiries came from Instagram in 4 weeks.')
    expect(first).toContain('240')
    expect(first).toContain('credits a month, about')

    const setting = cards[2].text().replace(/\s+/g, ' ')
    expect(setting).toMatch(/Now\s*3/)
    expect(setting).toMatch(/After\s*5/)

    for (const each of cards) {
      const labels = each.findAll('button').map((b) => b.text())
      expect(labels.filter((label) => !['Not now', 'Later'].includes(label))).toHaveLength(1)
      expect(labels).toContain('Not now')
      expect(labels).toContain('Later')
    }
    expect(text()).toContain('3 proposals this week.')
    expect(text()).toContain('Money in this week: 3 payments.')
    expect(text()).toContain('2 enquiries waited more than a day.')
  })

  it('switches at once, and the card goes', async () => {
    doProposal.mockResolvedValue({
      proposal: { ...SWITCH, state: 'done' },
      done: true,
      opens: null,
      target: SWITCH.target,
    })
    await show()
    await button('Switch it on').trigger('click')
    await flushPromises()
    expect(doProposal).toHaveBeenCalledWith('c-sample', 'p2')
    expect(body().findAll('article')).toHaveLength(2)
    expect(text()).toContain('Done: Switch on the follow-up of open quotes')
    expect(text()).toContain('1 card is answered already.')
  })

  it('opens HR’s team card for a team, with the proposal, and keeps the card open', async () => {
    doProposal.mockResolvedValue({ proposal: TEAM, done: false, opens: 'team', target: 'social_media' })
    teamCard.mockReturnValue(new Promise(() => {}))
    await show()
    await buttons('Add the social media team').at(-1).trigger('click')
    await flushPromises()
    expect(teamCard).toHaveBeenCalledWith('c-sample', 'social_media')
    expect(body().findAll('article')).toHaveLength(3)
  })

  it('puts a card away with Not now, without asking anything', async () => {
    notNow.mockResolvedValue({ ...SWITCH, state: 'not_now' })
    await show()
    const second = body().findAll('article')[1]
    await second.findAll('button').find((b) => b.text() === 'Not now').trigger('click')
    await flushPromises()
    expect(notNow).toHaveBeenCalledWith('c-sample', 'p2')
    expect(body().findAll('article')).toHaveLength(2)
    expect(body().find('[role="dialog"]').exists()).toBe(false)
  })

  it('puts a card under the others with Later', async () => {
    later.mockResolvedValue({ ...TEAM, later: true })
    await show()
    await body().findAll('article')[0].findAll('button').find((b) => b.text() === 'Later').trigger('click')
    await flushPromises()
    const cards = body().findAll('article')
    expect(cards).toHaveLength(3)
    expect(cards[2].text()).toContain('Put aside for later')
    expect(cards[2].findAll('button').map((b) => b.text())).not.toContain('Later')
  })

  it('says so when the card was answered already, and shows what is open now', async () => {
    doProposal.mockRejectedValue(new ApiError(409, 'answered', 'This was answered already.'))
    await show()
    listProposals.mockResolvedValue({ proposals: [TEAM, SETTING], has_weekly_look: true })
    await button('Switch it on').trigger('click')
    await flushPromises()
    expect(text()).toContain('This was answered already.')
    expect(body().findAll('article')).toHaveLength(2)
  })

  it('tells of an empty week, and of a look that needed help', async () => {
    await show({ ...RESULT, headline: 'Nothing to propose this week.', proposal_ids: [] })
    expect(text()).toContain('Aditi looked at the week. Nothing to propose.')
    expect(body().findAll('article')).toHaveLength(0)
    wrapper.unmount()

    await show({
      ...RESULT,
      headline: 'Aditi could not choose this week; nothing was proposed.',
      proposal_ids: [],
    })
    expect(text()).toContain('Aditi could not choose this week; nothing was proposed.')
  })

  it('shows nothing to staff, and does not ask for the cards', async () => {
    useSessionStore().selectCompany('c-real')
    await show()
    expect(listProposals).not.toHaveBeenCalled()
    expect(body().findAll('article')).toHaveLength(0)
    expect(button('Look now')).toBeUndefined()
  })

  it('starts the look now and opens it', async () => {
    lookNow.mockResolvedValue({ task_id: 't9', started: true })
    await show()
    await button('Look now').trigger('click')
    await flushPromises()
    expect(lookNow).toHaveBeenCalledWith('c-sample')
    expect(router.currentRoute.value.query).toEqual({ task: 't9' })
  })

  it('offers to start the weekly look while the company has none', async () => {
    listProposals.mockResolvedValue({ proposals: [SWITCH], has_weekly_look: false })
    startWeeklyLook.mockResolvedValue({ work_added: true, installed: true })
    await show()
    expect(button('Look now')).toBeUndefined()
    listProposals.mockResolvedValue({ proposals: [SWITCH], has_weekly_look: true })
    await button('Start the weekly look').trigger('click')
    await flushPromises()
    expect(startWeeklyLook).toHaveBeenCalledWith('c-sample')
    expect(text()).toContain('The weekly look is set up.')
  })
})
