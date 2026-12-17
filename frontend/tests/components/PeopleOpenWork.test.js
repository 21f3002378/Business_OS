import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { getWorkOf, listPeople, takeStep } from '@/api/people.js'
import PeopleOpenWork from '@/components/people/PeopleOpenWork.vue'

vi.mock('@/api/people.js', () => ({ getWorkOf: vi.fn(), listPeople: vi.fn(), takeStep: vi.fn() }))

const work = (changes) => ({
  id: 'w1',
  title: 'Pack the order',
  status: 'handed_in',
  person: 'Sana',
  notes: [],
  may: ['accept', 'send_back'],
  ...changes,
})

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
})

const show = async (props) => {
  const wrapper = mount(PeopleOpenWork, {
    props: { companyId: 'c1', ...props },
    global: { plugins: [PrimeVue] },
  })
  await flushPromises()
  return wrapper
}

describe('the work of people on Home and on a desk (S29-08)', () => {
  it('gives the owner Accept and Send back for a handed-in piece of work', async () => {
    listPeople.mockResolvedValue({ people: [{ id: 'p1' }, { id: 'p2' }] })
    getWorkOf.mockImplementation(async (_, id) => (id === 'p1' ? [work()] : []))

    const wrapper = await show({})

    const buttons = wrapper.findAll('button').map((b) => b.text())
    expect(wrapper.text()).toContain('Pack the order')
    expect(buttons).toContain('Accept')
    expect(buttons).toContain('Send back')
  })

  it('shows only the work of the person whose desk it is', async () => {
    getWorkOf.mockResolvedValue([work({ status: 'given', may: ['start'] })])

    const wrapper = await show({ memberId: 'p9' })

    expect(listPeople).not.toHaveBeenCalled()
    expect(getWorkOf).toHaveBeenCalledWith('c1', 'p9')
    expect(wrapper.findAll('button').map((b) => b.text())).toContain('Start')
  })

  it('leaves out finished work and shows nothing when there is none', async () => {
    listPeople.mockResolvedValue({ people: [{ id: 'p1' }] })
    getWorkOf.mockResolvedValue([work({ status: 'done' })])

    const wrapper = await show({})

    expect(wrapper.find('section').exists()).toBe(false)
  })

  it('shows nothing, and no error, where the user may not look', async () => {
    getWorkOf.mockRejectedValue(new Error('Not allowed'))

    const wrapper = await show({ memberId: 'p9' })

    expect(wrapper.text()).toBe('')
  })

  it('takes the step that is pressed and reads the work again', async () => {
    getWorkOf.mockResolvedValue([work({ status: 'given', may: ['start'] })])
    takeStep.mockResolvedValue({})
    const wrapper = await show({ memberId: 'p9' })

    await wrapper.findAll('button').find((b) => b.text() === 'Start').trigger('click')
    await flushPromises()

    expect(takeStep).toHaveBeenCalledWith('c1', 'w1', 'start', undefined)
    expect(getWorkOf).toHaveBeenCalledTimes(2)
  })
})
