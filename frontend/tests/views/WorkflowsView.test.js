import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import InputNumber from 'primevue/inputnumber'
import ToggleSwitch from 'primevue/toggleswitch'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as api from '@/api/definitions.js'
import { useSessionStore } from '@/stores/session.js'
import WorkflowsView from '@/views/WorkflowsView.vue'

import { ME } from '../helpers.js'
import { QUOTE_HISTORY, quoteCard, videoCard } from '../definitions.js'

vi.mock('@/api/definitions.js', () => ({
  getWorkflows: vi.fn(),
  previewWorkflow: vi.fn(),
  saveWorkflowVersion: vi.fn(),
  getHistory: vi.fn(),
  goBack: vi.fn(),
}))

let wrapper
let router

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = ME.user
  session.memberships = ME.memberships
  api.getWorkflows.mockResolvedValue({ workflows: [quoteCard(), videoCard()] })
  api.getHistory.mockResolvedValue(QUOTE_HISTORY)
})

afterEach(() => {
  wrapper?.unmount()
  vi.useRealTimers()
})

async function show(path = '/control/workflows') {
  router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/control/workflows', name: 'workflows', component: WorkflowsView }],
  })
  await router.push(path)
  wrapper = mount(WorkflowsView, { global: { plugins: [PrimeVue, router] } })
  await flushPromises()
}

const text = () => wrapper.text().replace(/\s+/g, ' ')
const buttons = (label) => wrapper.findAll('button').filter((b) => b.text() === label)
const button = (label) => buttons(label)[0]

describe('Control → Workflows', () => {
  it('shows each workflow in plain words, its version and its settings in large numbers', async () => {
    await show()
    expect(api.getWorkflows).toHaveBeenCalledWith('c-sample')
    expect(text()).toContain('Quote')
    expect(text()).toContain('Version 1, as it came')
    expect(text()).toContain('1. Kabir reads the enquiry.')
    expect(text()).toContain('3. Aditi sends it to you.')
    expect(text()).toContain('Starts: A new enquiry comes in')
    expect(wrapper.find('.settings dd').text()).toBe('7 days')
    expect(buttons('Make your own version')).toHaveLength(2)
    // The history is asked only on one workflow's page
    expect(api.getHistory).not.toHaveBeenCalled()
  })

  it('opens the editor of one workflow with the bounds of its file', async () => {
    await show()
    await button('Make your own version').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query.open).toBe('quote')
    expect(text()).not.toContain('Talking-head video')

    const input = wrapper.findComponent(InputNumber)
    expect(input.props('min')).toBe(1)
    expect(input.props('max')).toBe(60)
    expect(text()).toContain('From 1 to 60 days. It came with 7.')
    expect(text()).toContain('Change a setting or a step to see what changes.')
    expect(button('Save as version 2').attributes('disabled')).toBeDefined()
    // The history of the opened workflow is shown under it
    expect(api.getHistory).toHaveBeenCalledWith('c-sample', 'workflow', 'quote')
  })

  it('asks what changes at most once a second, and saves once', async () => {
    vi.useFakeTimers()
    api.previewWorkflow.mockResolvedValue({
      lines: ['Follow up after: 5 instead of 7.'],
      problems: [],
    })
    await show('/control/workflows?open=quote')
    await button('Make your own version').trigger('click')

    const input = wrapper.findComponent(InputNumber)
    input.vm.$emit('update:modelValue', 6)
    await flushPromises()
    input.vm.$emit('update:modelValue', 5)
    await flushPromises()
    expect(api.previewWorkflow).not.toHaveBeenCalled()
    expect(text()).toContain('Looking...')
    await vi.advanceTimersByTimeAsync(1000)

    expect(api.previewWorkflow).toHaveBeenCalledTimes(1)
    expect(api.previewWorkflow.mock.calls[0].slice(0, 3)).toEqual([
      'c-sample',
      'quote',
      { settings: { follow_up_after_days: 5 } },
    ])
    expect(text()).toContain('Follow up after: 5 instead of 7.')

    const saved = quoteCard({
      version: 2,
      as_it_came: false,
      label: 'Version 2, yours',
      settings: [{ ...quoteCard().settings[0], value: 5 }],
    })
    let answer
    api.saveWorkflowVersion.mockReturnValue(new Promise((resolve) => (answer = resolve)))
    await wrapper.find('form').trigger('submit')
    await wrapper.find('form').trigger('submit')
    answer({ version: 2, workflow: saved })
    await flushPromises()

    expect(api.saveWorkflowVersion).toHaveBeenCalledTimes(1)
    expect(api.saveWorkflowVersion).toHaveBeenCalledWith('c-sample', 'quote', {
      settings: { follow_up_after_days: 5 },
    })
    expect(text()).toContain('Saved as version 2. Work started before keeps its version.')
    expect(text()).toContain('Version 2, yours')
    expect(wrapper.find('.settings dd').text()).toBe('5 days')
    expect(api.getHistory).toHaveBeenCalledTimes(2)
  })

  it('shows the server’s problem and does not offer Save', async () => {
    vi.useFakeTimers()
    api.previewWorkflow.mockResolvedValue({ lines: [], problems: ['Choose a number from 1 to 60.'] })
    await show('/control/workflows?open=quote')
    await button('Make your own version').trigger('click')
    wrapper.findComponent(InputNumber).vm.$emit('update:modelValue', 61)
    await vi.advanceTimersByTimeAsync(1000)
    expect(text()).toContain('Choose a number from 1 to 60.')
    expect(button('Save as version 2').attributes('disabled')).toBeDefined()
  })

  it('switches an optional step off and adds a wait', async () => {
    vi.useFakeTimers()
    api.previewWorkflow.mockResolvedValue({ lines: ['Step switched off: Naina picks a picture.'], problems: [] })
    await show('/control/workflows?open=video_talking_head')
    await button('Make your own version').trigger('click')

    expect(text()).toContain('Steps you may switch off')
    wrapper.findComponent(ToggleSwitch).vm.$emit('update:modelValue', false)
    await button('This step also waits for ...').trigger('click')
    // "Aditi checks it" may also wait for the picture; the cut is its file's own wait
    const select = wrapper
      .findAllComponents({ name: 'Select' })
      .find((each) => each.props('ariaLabel') === 'Aditi checks it also waits for')
    expect(select.props('options').map((each) => each.key)).toEqual(['picture'])
    select.vm.$emit('update:modelValue', 'picture')
    await flushPromises()
    expect(text()).toContain('Also waits for Naina picks a picture')
    await vi.advanceTimersByTimeAsync(1000)

    expect(api.previewWorkflow.mock.calls.at(-1)[2]).toEqual({
      off: ['picture'],
      waits: { cut: [], picture: [], check: ['picture'] },
    })
  })

  it('goes back from the history and shows the card in use again', async () => {
    api.goBack.mockResolvedValue({
      kind: 'workflow',
      key: 'quote',
      from_version: 2,
      to_version: 1,
      new_version: 3,
    })
    await show('/control/workflows?open=quote')
    api.getWorkflows.mockResolvedValue({
      workflows: [quoteCard({ version: 3, as_it_came: false, label: 'Version 3, yours' }), videoCard()],
    })
    await button('Go back to version 1').trigger('click')
    await button('Yes, go back to version 1').trigger('click')
    await flushPromises()
    expect(api.goBack).toHaveBeenCalledWith('c-sample', 'workflow', 'quote', 1)
    expect(api.getWorkflows).toHaveBeenCalledTimes(2)
    expect(text()).toContain('Version 3, yours')
  })
})
