import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as api from '@/api/review.js'
import OrderReview from '@/components/clients/OrderReview.vue'

vi.mock('@/api/review.js', async (original) => ({
  ...(await original()),
  getPanel: vi.fn(),
  openReview: vi.fn(),
  giveRound: vi.fn(),
  writeOk: vi.fn(),
  correctWords: vi.fn(),
  makeLink: vi.fn(),
  pasteComments: vi.fn(),
  ownerDoor: vi.fn(),
}))

const mountIt = () =>
  mount(OrderReview, {
    props: { companyId: 'c', orderId: 'o' },
    global: { plugins: [PrimeVue], stubs: { ReviewView: { template: '<div>the client page</div>' } } },
  })
const button = (wrapper, text) => wrapper.findAll('button').find((each) => each.text() === text)

const panel = (more = {}) => ({
  review: { id: 'r', round: 1, state: 'answered', sections: [], waiting: [], language: 'en' },
  changes: [],
  link_is_on: false,
  may_write_ok: false,
  ok_written: false,
  ...more,
})

const row = (more = {}) => ({
  note_id: 'n1',
  section: 2,
  section_title: 'Baking',
  at_second: 72,
  kind: 'cut_this',
  text: 'No price',
  by: 'client',
  source: 'page',
  rule: 'must_cut',
  phrases: ['P004'],
  heading_new: null,
  for_a_person: false,
  ...more,
})

describe('the owner side of the review (S40-05, S40-06)', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    api.ownerDoor.mockReturnValue({})
  })

  it('opens the client view only when the owner presses', async () => {
    api.getPanel.mockResolvedValue(panel({ review: null }))
    api.openReview.mockResolvedValue(panel())
    const wrapper = mountIt()
    await flushPromises()
    expect(api.openReview).not.toHaveBeenCalled()
    await button(wrapper, 'Open the client view').trigger('click')
    await flushPromises()
    expect(api.openReview).toHaveBeenCalledWith('c', 'o')
    expect(wrapper.text()).toContain('the client page')
  })

  it('shows the change list and gives round 2 on the press', async () => {
    api.getPanel.mockResolvedValue(panel({ changes: [row()] }))
    api.giveRound.mockResolvedValue(panel({ changes: [] }))
    const wrapper = mountIt()
    await flushPromises()
    expect(wrapper.text()).toContain('1:12')
    expect(wrapper.text()).toContain('These words are cut next time')
    await button(wrapper, 'Give round 2').trigger('click')
    await flushPromises()
    expect(api.giveRound).toHaveBeenCalledWith('c', 'o', {})
  })

  it('asks first when the round is beyond the quote', async () => {
    api.getPanel.mockResolvedValue(panel({ changes: [row()] }))
    api.giveRound.mockRejectedValueOnce(
      Object.assign(new Error('This is more rounds than the quote has.'), { code: 'round_costs' }),
    )
    const wrapper = mountIt()
    await flushPromises()
    await button(wrapper, 'Give round 2').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('Is it free, or paid for?')
    api.giveRound.mockResolvedValue(panel())
    await button(wrapper, 'Free').trigger('click')
    await flushPromises()
    expect(api.giveRound).toHaveBeenLastCalledWith('c', 'o', { free: true })
  })

  it('asks for the right words of a wrong-word note by typing', async () => {
    api.getPanel.mockResolvedValue(
      panel({ changes: [row({ kind: 'words_wrong', rule: 'words', caption: 'Today we bake' })] }),
    )
    api.correctWords.mockResolvedValue(panel())
    const wrapper = mountIt()
    await flushPromises()
    expect(wrapper.text()).toContain('The caption now says: Today we bake')
    await wrapper.find('input').setValue('Today we bake bread')
    await button(wrapper, 'Save the words').trigger('click')
    expect(api.correctWords).toHaveBeenCalledWith('c', 'o', 'n1', 'Today we bake bread')
  })

  it('writes down the clients OK only on the press', async () => {
    api.getPanel.mockResolvedValue(panel({ review: { ...panel().review, state: 'approved' }, may_write_ok: true }))
    api.writeOk.mockResolvedValue(panel({ ok_written: true }))
    const wrapper = mountIt()
    await flushPromises()
    expect(api.writeOk).not.toHaveBeenCalled()
    await button(wrapper, "Write down the client's OK").trigger('click')
    await flushPromises()
    expect(api.writeOk).toHaveBeenCalledWith('c', 'o')
    expect(wrapper.text()).toContain("client's OK is written down")
  })

  it('says why the link does not work yet', async () => {
    api.getPanel.mockResolvedValue(panel())
    api.makeLink.mockRejectedValue(new Error('The link for the client is switched off until the app is online.'))
    const wrapper = mountIt()
    await flushPromises()
    await button(wrapper, 'Link for the client').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('switched off')
  })

  it('sends the pasted message to be sorted and clears the box', async () => {
    api.getPanel.mockResolvedValue(panel())
    api.pasteComments.mockResolvedValue(panel())
    const wrapper = mountIt()
    await flushPromises()
    expect(button(wrapper, 'Sort these comments').attributes('disabled')).toBeDefined()
    await wrapper.find('textarea').setValue('Cut the price at 2:15')
    await button(wrapper, 'Sort these comments').trigger('click')
    await flushPromises()
    expect(api.pasteComments).toHaveBeenCalledWith('c', 'o', 'Cut the price at 2:15')
    expect(wrapper.find('textarea').element.value).toBe('')
  })
})
