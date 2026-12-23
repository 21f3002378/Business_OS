import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { setTicks, takeStep } from '@/api/people.js'
import WorkCard from '@/components/people/WorkCard.vue'

vi.mock('@/api/people.js', () => ({ takeStep: vi.fn(), setTicks: vi.fn() }))

const work = (more = {}) => ({
  id: 't1',
  title: 'First cut',
  status: 'started',
  person_name: 'Ravi',
  notes: [],
  may: ['hand_in'],
  due_on: null,
  late: false,
  by_owner: false,
  job: {
    step: 'First cut',
    brief: 'What: promo reel',
    details: [{ label: 'Deadline', words: '15 January' }],
    material: 'https://drive.example.com/gym',
    checklist: [{ key: 'formats', text: 'The formats asked are exported', ticked: false }],
    link: '',
  },
  ...more,
})
const show = (w = work()) =>
  mount(WorkCard, { props: { companyId: 'c', work: w }, global: { plugins: [PrimeVue] } })

beforeEach(() => vi.resetAllMocks())

describe('WorkCard of a piece of a job', () => {
  it('shows the brief, the details, the footage link and the list', () => {
    const wrapper = show()
    expect(wrapper.text()).toContain('What: promo reel')
    expect(wrapper.text()).toContain('15 January')
    expect(wrapper.get('a').attributes('href')).toBe('https://drive.example.com/gym')
    expect(wrapper.text()).toContain('The formats asked are exported')
  })

  it('keeps a tick at once', async () => {
    setTicks.mockResolvedValue({})
    const wrapper = show()
    await wrapper.get('input[type=checkbox]').setValue(true)
    expect(setTicks).toHaveBeenCalledWith('c', 't1', { formats: true })
  })

  it('hands in with the link', async () => {
    takeStep.mockResolvedValue({})
    const wrapper = show()
    await wrapper.get('input[type=url]').setValue('https://drive.example.com/out')
    await wrapper.findAll('button').find((b) => b.text().length).trigger('click')
    await flushPromises()
    expect(takeStep).toHaveBeenCalledWith('c', 't1', 'hand_in', undefined, 'https://drive.example.com/out')
  })

  it('hands in with the hours spent', async () => {
    takeStep.mockResolvedValue({})
    const wrapper = show()
    await wrapper.get('input[type=number]').setValue('2.5')
    await wrapper.findAll('button').find((b) => b.text().length).trigger('click')
    await flushPromises()
    expect(takeStep).toHaveBeenCalledWith('c', 't1', 'hand_in', undefined, undefined, 2.5)
  })

  it('hands in with no hours when none are written', async () => {
    takeStep.mockResolvedValue({})
    const wrapper = show()
    await wrapper.findAll('button').find((b) => b.text().length).trigger('click')
    await flushPromises()
    expect(takeStep).toHaveBeenCalledWith('c', 't1', 'hand_in', undefined)
  })

  it('shows no brief for other work', () => {
    const wrapper = show(work({ job: null }))
    expect(wrapper.text()).not.toContain('The brief')
  })
})
