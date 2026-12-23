import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '@/api/client.js'
import * as api from '@/api/definitions.js'
import OwnListsPanel from '@/components/control/OwnListsPanel.vue'

import { handIn, historyLine, jobSteps, listLine, replyPlan } from '../definitions.js'

vi.mock('@/api/definitions.js', () => ({
  getOwnLists: vi.fn(),
  getList: vi.fn(),
  copyList: vi.fn(),
  changeList: vi.fn(),
  newTextPlan: vi.fn(),
  getHistory: vi.fn(),
  goBack: vi.fn(),
}))

let wrapper

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
  api.getOwnLists.mockResolvedValue({
    lists: [
      listLine('steps', 'design_job', { title: 'A design job' }),
      listLine('checklist', 'video_hand_in', { title: 'A video that is handed in', used_by: ['Editor'] }),
    ],
  })
  api.getHistory.mockResolvedValue({ kind: 'checklist', key: 'video_hand_in', history: [historyLine(1)] })
})

afterEach(() => wrapper?.unmount())

async function show() {
  wrapper = mount(OwnListsPanel, { props: { companyId: 'c1' }, global: { plugins: [PrimeVue] } })
  await flushPromises()
}

const text = () => wrapper.text().replace(/\s+/g, ' ')
const buttons = (label) => wrapper.findAll('button').filter((b) => b.text() === label)
const button = (label) => buttons(label)[0]

async function openChecklist(list = handIn()) {
  api.getList.mockResolvedValue(list)
  await buttons('Open')[1].trigger('click')
  await flushPromises()
}

describe('Your checklists and texts', () => {
  it('lists what the company uses, where each came from and who uses it', async () => {
    await show()
    const rows = wrapper.findAll('ul.rows > li').map((li) => li.text())
    expect(rows[0]).toContain('Step list')
    expect(rows[0]).toContain('A design job')
    expect(text()).toContain('A video that is handed in')
    expect(text()).toContain('Used by: Editor')
    expect(text()).toContain('Version 1, as it came')
  })

  it('makes your own copy of a list as it came, then shows its editor', async () => {
    await show()
    await openChecklist()
    expect(api.getList).toHaveBeenCalledWith('c1', 'checklist', 'video_hand_in')
    expect(text()).toContain('Make your own copy to change it.')
    expect(wrapper.find('input').exists()).toBe(false)

    api.copyList.mockResolvedValue(handIn({ yours: true, label: 'Version 1, yours' }))
    await button('Make your own copy').trigger('click')
    await flushPromises()
    expect(api.copyList).toHaveBeenCalledWith('c1', 'checklist', 'video_hand_in')
    expect(text()).toContain('Your own copy is version 1. Change it below.')
    expect(text()).toContain('Version 1, yours')
    expect(wrapper.find('form').exists()).toBe(true)
  })

  it('shows a point the app checks locked, and saves one more point as a version', async () => {
    await show()
    await openChecklist(handIn({ yours: true, label: 'Version 1, yours' }))

    const rows = wrapper.findAll('ol.rows > li')
    expect(rows[0].text()).toContain('The link to the finished work is given')
    expect(rows[0].text()).toContain('Checked by the app')
    expect(rows[0].find('input').exists()).toBe(false)
    expect(rows[0].find('button').exists()).toBe(false)
    expect(rows[1].find('input').element.value).toBe('The length is as the brief asks')

    await button('Add a point').trigger('click')
    const inputs = wrapper.findAll('ol.rows input')
    await inputs.at(-1).setValue('  The sound is clear  ')
    api.changeList.mockResolvedValue(handIn({ yours: true, version: 2, label: 'Version 2, yours' }))
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(api.changeList).toHaveBeenCalledWith('c1', 'checklist', 'video_hand_in', {
      title: 'A video that is handed in',
      items: [
        { key: 'link_given', text: 'The link to the finished work is given' },
        { key: 'length_as_asked', text: 'The length is as the brief asks' },
        { text: 'The sound is clear' },
      ],
    })
    expect(text()).toContain('Saved as version 2.')
    expect(text()).toContain('Version 2, yours')
    // The history is there, closed until it is opened
    expect(button('History')).toBeDefined()
  })

  it('shows the server’s refusal of a save', async () => {
    await show()
    await openChecklist(handIn({ yours: true }))
    api.changeList.mockRejectedValue(new ApiError(422, 'validation_failed', 'Nothing changed.'))
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(text()).toContain('Nothing changed.')
  })

  it('edits a step list within its bounds', async () => {
    await show()
    api.getList.mockResolvedValue(jobSteps({ yours: true }))
    await buttons('Open')[0].trigger('click')
    await flushPromises()

    const days = wrapper.findAllComponents({ name: 'InputNumber' })
    expect(days[0].props('min')).toBe(1)
    expect(days[0].props('max')).toBe(60)
    await button('Add a step').trigger('click')
    const titles = wrapper.findAll('ol.rows li .grow input')
    await titles.at(-1).setValue('Hand it over')
    api.changeList.mockResolvedValue(jobSteps({ yours: true, version: 2 }))
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(api.changeList.mock.calls[0][3].steps).toEqual([
      { key: 'brief', title: 'Read the brief', days: 1, skill: '' },
      { key: 'draft', title: 'Make a draft', days: 3, skill: 'design' },
      { title: 'Hand it over', days: 1, skill: '' },
    ])
  })

  it('makes a text plan of your own and edits the words it never says', async () => {
    await show()
    api.newTextPlan.mockResolvedValue(replyPlan())
    await button('Make your own text plan').trigger('click')
    await wrapper.find('input[maxlength="60"]').setValue('Reply')
    await button('Make it').trigger('click')
    await flushPromises()
    expect(api.newTextPlan).toHaveBeenCalledWith('c1', 'Reply', undefined)
    expect(text()).toContain('Reply is made.')

    await wrapper.find('input[aria-label="A word it never says"]').setValue('guaranteed')
    await button('Add').trigger('click')
    api.changeList.mockResolvedValue(replyPlan({ version: 2 }))
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(api.changeList).toHaveBeenCalledWith('c1', 'text', 'own_reply', {
      about: 'A short reply from the facts only.',
      never_say: ['free', 'guaranteed'],
      longest: 80,
      fewest_sentences: 1,
      most_sentences: 3,
    })
  })
})
