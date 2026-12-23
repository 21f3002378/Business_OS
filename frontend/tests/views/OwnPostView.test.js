import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import Select from 'primevue/select'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as definitions from '@/api/definitions.js'
import * as api from '@/api/ownPosts.js'
import { useSessionStore } from '@/stores/session.js'
import OwnPostView from '@/views/OwnPostView.vue'

import { ME } from '../helpers.js'
import { FORM, PASSED, design, ownCard } from '../ownPosts.js'

vi.mock('@/api/ownPosts.js', () => ({
  getOwnPostForm: vi.fn(),
  listOwnPosts: vi.fn(),
  getOwnPost: vi.fn(),
  createOwnPost: vi.fn(),
  saveOwnPost: vi.fn(),
  getExamPrice: vi.fn(),
  startExam: vi.fn(),
  addOwnPost: vi.fn(),
  useOwnPostVersion: vi.fn(),
}))
vi.mock('@/api/definitions.js', () => ({
  getHistory: vi.fn(),
  goBack: vi.fn(),
  newTextPlan: vi.fn(),
  changeList: vi.fn(),
}))
vi.mock('@/api/posts.js', () => ({ markPerson: vi.fn() }))
vi.mock('@/api/tasks.js', () => ({ getTask: vi.fn() }))

let wrapper
let router

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = ME.user
  session.memberships = ME.memberships
  api.getOwnPostForm.mockResolvedValue(FORM)
})
afterEach(() => {
  wrapper?.unmount()
  vi.restoreAllMocks()
})

const Empty = { template: '<div />' }

async function show(path = '/control/team/own') {
  router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/control/team', name: 'team', component: Empty },
      { path: '/control/team/own/:key?', name: 'own-post', component: OwnPostView },
      { path: '/office/employee/:memberId', name: 'desk', component: Empty },
    ],
  })
  await router.push(path)
  wrapper = mount(OwnPostView, { global: { plugins: [PrimeVue, router] } })
  await flushPromises()
}

const text = () => wrapper.text().replace(/\s+/g, ' ')
const button = (label) => wrapper.findAll('button').find((b) => b.text() === label)

describe('Make your own post', () => {
  it('shows the four parts and Save as the one main button, with no test yet', async () => {
    await show()
    expect(text()).toContain('Make your own post')
    for (const part of ['The job', 'What it does', 'What it knows', 'Your examples']) {
      expect(wrapper.find(`h2[id^="part-"]`).exists()).toBe(true)
      expect(text()).toContain(part)
    }
    expect(button('Save')).toBeDefined()
    expect(button('Test with my examples')).toBeUndefined()
    expect(api.getOwnPost).not.toHaveBeenCalled()
  })

  it('shows the boss that code chooses and never lets the owner choose one', async () => {
    await show()
    const selects = wrapper.find('#part-job').findAllComponents(Select)
    // The only choice of the job part is the department
    expect(selects).toHaveLength(1)
    expect(selects[0].props('options').map((each) => each.key)).toEqual(['leadership', 'support', 'sales'])
    selects[0].vm.$emit('update:modelValue', 'sales')
    await flushPromises()
    expect(wrapper.find('[data-boss]').text()).toBe('Reports to: Kabir (Sales Lead)')
  })

  it('says what is missing before it saves anything', async () => {
    await show()
    await button('Save').trigger('click')
    await flushPromises()
    expect(api.createOwnPost).not.toHaveBeenCalled()
    expect(text()).toContain('Give the post a title of 3 to 60 letters.')
    expect(text()).toContain('Choose one to three kinds of work.')
  })

  it('saves first, then offers the test with its price', async () => {
    api.createOwnPost.mockResolvedValue(ownCard())
    api.getOwnPost.mockResolvedValue(ownCard())
    await show()

    await wrapper.find('#part-job input[maxlength="60"]').setValue('Instagram reply helper')
    await wrapper.find('#part-job input[maxlength="200"]').setValue('Sorts messages and writes a reply.')
    wrapper.find('#part-job').findComponent(Select).vm.$emit('update:modelValue', 'support')
    await wrapper.find('[data-ability="ab.sort"] input').setValue(true)
    const names = wrapper.findAll('input[data-sort-name]')
    await names[0].setValue('Price question')
    await names[1].setValue('Other')
    const means = wrapper.findAll('[data-work="ab.sort"] input[maxlength="200"]')
    await means[0].setValue('asks what it costs')
    await means[1].setValue('anything else')

    await button('Save').trigger('click')
    await flushPromises()

    expect(api.createOwnPost).toHaveBeenCalledTimes(1)
    const [companyId, sent] = api.createOwnPost.mock.calls[0]
    expect(companyId).toBe('c-sample')
    expect(sent).toMatchObject({
      title: 'Instagram reply helper',
      department: 'support',
      works: [{ ability: 'ab.sort', title: 'Sort a message' }],
      then: null,
      examples: [],
    })
    expect(router.currentRoute.value.params.key).toBe('own_1')
    expect(text()).toContain('Saved as version 1, a draft. Nothing works yet.')
    expect(text()).toContain('This costs 10 credits. About a minute.')
    expect(button('Test with my examples')).toBeDefined()
  })
})

describe('the page of an own post', () => {
  it('shows its state, its test line and the version in use', async () => {
    api.getOwnPost.mockResolvedValue(
      ownCard({
        version: 2,
        newest_version: 2,
        in_use_version: 1,
        state: 'draft',
        state_label: 'Draft',
        exam: PASSED,
        passed: true,
        exam_line: 'Passed: 5 of 5, 23 Dec',
        can_test: false,
        can_use: true,
        member: { id: 'm-zara', name: 'Zara', kind: 'ai', status: 'active' },
      }),
    )
    await show('/control/team/own/own_1')
    expect(api.getOwnPost).toHaveBeenCalledWith('c-sample', 'own_1', null)
    expect(text()).toContain('Instagram reply helper')
    expect(text()).toContain('Version 2, in use: version 1.')
    expect(text()).toContain('Passed: 5 of 5, 23 Dec')
    expect(button('Use this version')).toBeDefined()
    // The design is in the form; nothing changed, so Save is not offered
    expect(button('Save')).toBeUndefined()
    expect(wrapper.find('#part-job input[maxlength="60"]').element.value).toBe('Instagram reply helper')
  })

  it('makes a change a new version with PUT', async () => {
    api.getOwnPost.mockResolvedValue(ownCard())
    api.saveOwnPost.mockResolvedValue(ownCard({ version: 2, newest_version: 2, design: design({ title: 'Reply helper' }) }))
    await show('/control/team/own/own_1')
    await wrapper.find('#part-job input[maxlength="60"]').setValue('Reply helper')
    expect(button('Test with my examples').element.disabled).toBe(true)
    await button('Save').trigger('click')
    await flushPromises()
    expect(api.saveOwnPost).toHaveBeenCalledWith('c-sample', 'own_1', design({ title: 'Reply helper' }))
    expect(text()).toContain('Saved as version 2, a draft.')
  })

  it('shows the history with Use this version for a passed version', async () => {
    api.getOwnPost.mockResolvedValue(
      ownCard({ version: 2, newest_version: 2, in_use_version: 2, member: { id: 'm-zara', name: 'Zara', kind: 'ai', status: 'active' } }),
    )
    definitions.getHistory.mockResolvedValue({
      kind: 'post',
      key: 'own_1',
      history: [
        { version: 2, state: 'active', state_label: 'In use', label: 'Version 2', in_use: true, change: [], exam: PASSED },
        { version: 1, state: 'retired', state_label: 'Older version', label: 'Version 1', in_use: false, change: [], exam: PASSED },
      ],
    })
    api.useOwnPostVersion.mockResolvedValue(ownCard({ version: 1, in_use_version: 1 }))
    await show('/control/team/own/own_1')
    await button('History').trigger('click')
    await flushPromises()
    expect(definitions.getHistory).toHaveBeenCalledWith('c-sample', 'post', 'own_1')
    expect(button('Show version 1')).toBeDefined()
    const uses = wrapper.findAll('button').filter((b) => b.text() === 'Use this version')
    expect(uses).toHaveLength(1)
    await uses[0].trigger('click')
    await flushPromises()
    expect(api.useOwnPostVersion).toHaveBeenCalledWith('c-sample', 'own_1', 1)
  })

  it('shows one part at a time on a phone, with Save at the end', async () => {
    const real = window.matchMedia
    vi.spyOn(window, 'matchMedia').mockImplementation((query) => ({
      ...real(query),
      matches: query.includes('max-width'),
    }))
    await show()
    expect(text()).toContain('Part 1 of 4')
    expect(wrapper.findAll('section.part')).toHaveLength(1)
    expect(button('Save')).toBeUndefined()
    for (let step = 0; step < 3; step++) {
      await wrapper.findAll('button').find((b) => b.text().startsWith('Next:')).trigger('click')
      await flushPromises()
    }
    expect(text()).toContain('Part 4 of 4')
    expect(text()).toContain('examples ready')
    expect(button('Save')).toBeDefined()
  })
})
