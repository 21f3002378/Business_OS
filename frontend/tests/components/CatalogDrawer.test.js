/** S45-10: the catalog beside the office: teams and posts, a search, and picking. */
import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { listPosts } from '@/api/posts.js'
import { listTeams } from '@/api/teams.js'
import CatalogDrawer from '@/components/office/CatalogDrawer.vue'
import { DRAG_TYPE } from '@/lib/catalogPick.js'

vi.mock('@/api/teams.js', () => ({ listTeams: vi.fn() }))
vi.mock('@/api/posts.js', () => ({ listPosts: vi.fn(), addAiPost: vi.fn() }))
vi.mock('@/api/research.js', () => ({ askVikram: vi.fn(), answerOfTask: vi.fn() }))

const post = (key, changes = {}) => ({
  key,
  title: key,
  required: false,
  offered: true,
  held: false,
  holder: null,
  holder_name: null,
  person_only: false,
  offered_as_ai: true,
  tested: [],
  credits_a_month: 0,
  ...changes,
})
const team = (key, title, changes = {}) => ({
  key,
  version: 1,
  title,
  about: `${title} does its work.`,
  department: key,
  department_there: false,
  set_up: false,
  needs_met: true,
  missing_need: null,
  credits_a_month: 40,
  posts: [post(`${key}_lead`, { required: true }), post(`${key}_helper`)],
  workflows: [],
  rules: [],
  needs: [],
  ...changes,
})
const TEAMS = {
  teams: [
    team('sales', 'Sales team', { set_up: true }),
    team('studio', 'Studio team', {
      needs_met: false,
      missing_need: 'This team needs the video pack: it comes with the Studio department.',
    }),
    team('support', 'Support team'),
  ],
}
const POSTS = {
  posts: [
    { key: 'ceo', title: 'CEO', must: true, holder: 'ai', does: 'Leads.', name: 'Aditi' },
    {
      key: 'analyst',
      title: 'Analyst',
      name: 'Tara',
      does: 'Answers questions about the numbers.',
      must: false,
      holder: null,
      person_only: false,
      offered_as_ai: true,
      tested: ['Passed 19 of 20 questions.'],
      credits_a_month: 12,
    },
    {
      key: 'editor',
      title: 'Editor',
      name: 'Editor',
      does: 'Finishes the cuts by hand.',
      must: false,
      holder: null,
      person_only: true,
      offered_as_ai: false,
      tested: [],
      credits_a_month: 0,
    },
    { key: 'receptionist', title: 'Receptionist', must: false, holder: 'ai', does: 'Answers.' },
  ],
}

let wrapper
const realMatchMedia = window.matchMedia

function phoneWidth(on) {
  window.matchMedia = (query) => ({ ...realMatchMedia(query), matches: on })
}

beforeEach(() => {
  vi.resetAllMocks()
  listTeams.mockResolvedValue(TEAMS)
  listPosts.mockResolvedValue(POSTS)
})

afterEach(() => {
  wrapper?.unmount()
  window.matchMedia = realMatchMedia
})

async function open(props = {}) {
  wrapper = mount(CatalogDrawer, {
    props: { companyId: 'c1', open: true, picked: null, ...props },
    attachTo: document.body,
    global: { plugins: [PrimeVue] },
  })
  await flushPromises()
  return wrapper
}

const items = () => wrapper.findAll('button.item')
const itemTitles = () => items().map((each) => each.find('b').text())

describe('CatalogDrawer', () => {
  it('lists the teams and the open posts, with what each needs and costs', async () => {
    await open()
    expect(wrapper.find('h2').text()).toBe('Catalog')
    expect(itemTitles()).toEqual(['Sales team', 'Studio team', 'Support team', 'Analyst', 'Editor'])
    const sales = wrapper.get('[data-item="team:sales"]')
    expect(sales.text()).toContain('Set up')
    expect(sales.text()).toContain('2 posts')
    const studio = wrapper.get('[data-item="team:studio"]')
    expect(studio.text()).toContain('needs the video pack')
    const tara = wrapper.get('[data-item="post:analyst"]')
    expect(tara.text()).toContain('AI')
    expect(tara.text()).toContain('Passed 19 of 20 questions.')
    expect(tara.text()).toContain('About 12 credits a month')
    const editor = wrapper.get('[data-item="post:editor"]')
    expect(editor.text()).toContain('Person')
    expect(editor.text()).not.toContain('credits')
  })

  it('loads nothing while it is closed', async () => {
    await open({ open: false })
    expect(wrapper.find('aside').exists()).toBe(false)
    expect(listTeams).not.toHaveBeenCalled()
  })

  it('filters both groups by the search', async () => {
    await open()
    await wrapper.get('input[type="search"]').setValue('numbers')
    expect(itemTitles()).toEqual(['Analyst'])
    expect(wrapper.text()).toContain('No team fits these words.')
    await wrapper.get('input[type="search"]').setValue('SUPPORT')
    expect(itemTitles()).toEqual(['Support team'])
    expect(wrapper.text()).toContain('No open post fits these words.')
  })

  it('picks an item on a press, and shows which one is picked', async () => {
    await open({ picked: { kind: 'team', key: 'support', title: 'Support team' } })
    expect(wrapper.get('[data-item="team:support"]').attributes('aria-pressed')).toBe('true')
    expect(wrapper.get('[data-item="post:analyst"]').attributes('aria-pressed')).toBe('false')
    await wrapper.get('[data-item="post:analyst"]').trigger('click')
    expect(wrapper.emitted('pick')).toEqual([[{ kind: 'post', key: 'analyst', title: 'Analyst' }]])
    expect(wrapper.emitted('update:open')).toBeUndefined()
  })

  it('steps aside after a pick on a phone, and cannot be dragged there', async () => {
    phoneWidth(true)
    await open()
    expect(wrapper.get('[data-item="team:support"]').attributes('draggable')).toBe('false')
    await wrapper.get('[data-item="team:support"]').trigger('click')
    expect(wrapper.emitted('pick')).toHaveLength(1)
    expect(wrapper.emitted('update:open')).toEqual([[false]])
  })

  it('puts the item on a drag on a wide screen', async () => {
    await open()
    const item = wrapper.get('[data-item="team:support"]')
    expect(item.attributes('draggable')).toBe('true')
    const kept = {}
    const dataTransfer = { setData: (type, value) => (kept[type] = value), effectAllowed: '' }
    await item.trigger('dragstart', { dataTransfer })
    expect(JSON.parse(kept[DRAG_TYPE])).toEqual({
      kind: 'team',
      key: 'support',
      title: 'Support team',
    })
  })

  it('closes with Esc or its button, but Esc only ends a pick while one is on', async () => {
    await open({ picked: { kind: 'team', key: 'support', title: 'Support team' } })
    await wrapper.get('aside').trigger('keydown', { key: 'Escape' })
    expect(wrapper.emitted('update:open')).toBeUndefined()
    await wrapper.setProps({ picked: null })
    await wrapper.get('aside').trigger('keydown', { key: 'Escape' })
    await wrapper.get('[aria-label="Close the catalog"]').trigger('click')
    expect(wrapper.emitted('update:open')).toEqual([[false], [false]])
  })

  it('gives the focus back to an item when asked', async () => {
    await open()
    wrapper.vm.focusItem({ kind: 'post', key: 'analyst' })
    expect(document.activeElement).toBe(wrapper.get('[data-item="post:analyst"]').element)
  })
})
