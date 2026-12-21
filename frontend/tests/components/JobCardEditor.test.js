import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { getJobCard, saveJobCard, undoJobCard } from '@/api/members.js'
import JobCardEditor from '@/components/office/JobCardEditor.vue'

vi.mock('@/api/members.js', () => ({
  getJobCard: vi.fn(),
  saveJobCard: vi.fn(),
  undoJobCard: vi.fn(),
  defaultJobCard: vi.fn(),
}))

const CARD = {
  mission: 'Keeps the money books.',
  duties: ['Write bills'],
  locked_limits: ['Never pays without the owner'],
  own_limits: [],
  may_use: [],
  changed_by_owner: false,
  can_undo: false,
  warnings: [],
}

beforeEach(() => vi.resetAllMocks())

async function open() {
  getJobCard.mockResolvedValue(CARD)
  const wrapper = mount(JobCardEditor, {
    props: { companyId: 'c1', memberId: 'm1' },
    global: { plugins: [PrimeVue] },
  })
  await wrapper.find('button').trigger('click')
  await flushPromises()
  return wrapper
}
const button = (wrapper, label) => wrapper.findAll('button').find((b) => b.text() === label)

describe('the job card editor', () => {
  it('shows the locked lines as text, not as fields', async () => {
    const wrapper = await open()

    expect(wrapper.text()).toContain('Never pays without the owner')
    expect(wrapper.text()).toContain('Set by the app')
    expect(wrapper.findAll('input').map((each) => each.element.value)).toEqual([
      'Keeps the money books.',
      'Write bills',
    ])
  })

  it('saves the changed duties and shows the warning', async () => {
    saveJobCard.mockResolvedValue({
      ...CARD,
      duties: ['Write bills', 'Pay the seller'],
      changed_by_owner: true,
      can_undo: true,
      warnings: ['Only you approve and pay. The employee will still ask you first.'],
    })
    const wrapper = await open()
    await button(wrapper, 'Add a duty').trigger('click')
    await wrapper.findAll('input')[2].setValue('Pay the seller')
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(saveJobCard).toHaveBeenCalledWith('c1', 'm1', {
      mission: 'Keeps the money books.',
      duties: ['Write bills', 'Pay the seller'],
      own_limits: [],
    })
    expect(wrapper.text()).toContain('Only you approve and pay')
    expect(button(wrapper, 'Undo last change')).toBeTruthy()
    undoJobCard.mockResolvedValue(CARD)
  })
})
