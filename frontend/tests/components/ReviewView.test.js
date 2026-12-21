import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { describe, expect, it, vi } from 'vitest'

import ReviewView from '@/components/clients/ReviewView.vue'

const section = (number, title, more = {}) => ({
  number,
  title,
  start: number * 20,
  end: number * 20 + 19,
  good: false,
  notes: [],
  ...more,
})

const review = (more = {}) => ({
  id: 'r1',
  round: 1,
  state: 'open',
  sections: [section(1, 'Hello'), section(2, 'Baking')],
  video_url: '/api/v1/video-review/t/video',
  waiting: [1, 2],
  language: 'en',
  ...more,
})

const door = (first, after = {}) => ({
  get: vi.fn().mockResolvedValue(first),
  note: vi.fn().mockResolvedValue(after.note ?? first),
  good: vi.fn().mockResolvedValue(after.good ?? first),
  send: vi.fn().mockResolvedValue(after.send ?? first),
  approveAll: vi.fn().mockResolvedValue(after.approve ?? first),
  review: (answer) => answer,
})

const mountIt = (given) =>
  mount(ReviewView, { props: { door: given }, global: { plugins: [PrimeVue] } })
const button = (wrapper, text, nth = 0) =>
  wrapper.findAll('button').filter((each) => each.text() === text)[nth]

describe('the client review page (S40-02)', () => {
  it('shows the player and the sections, and Approve all waits for every section', async () => {
    const given = door(review())
    const wrapper = mountIt(given)
    await flushPromises()
    expect(wrapper.find('video').attributes('src')).toBe('/api/v1/video-review/t/video')
    expect(wrapper.text()).toContain('Hello')
    expect(wrapper.text()).toContain('Baking')
    expect(button(wrapper, 'Approve all').attributes('disabled')).toBeDefined()
    expect(button(wrapper, 'Send my changes').attributes('disabled')).toBeDefined()
  })

  it('says Looks good for a section', async () => {
    const good = review({ sections: [section(1, 'Hello', { good: true }), section(2, 'Baking')] })
    const given = door(review(), { good })
    const wrapper = mountIt(given)
    await flushPromises()
    await button(wrapper, 'Looks good').trigger('click')
    await flushPromises()
    expect(given.good).toHaveBeenCalledWith(1)
    expect(wrapper.text()).toContain('Looks good')
  })

  it('takes a change with its second and kind, and a new heading', async () => {
    const withNote = review({
      sections: [
        section(1, 'Hello'),
        section(2, 'Baking', {
          notes: [
            { id: 'n', section: 2, at_second: 12, kind: 'cut_this', text: 'No price', by: 'client' },
          ],
        }),
      ],
    })
    const given = door(review(), { note: withNote })
    const wrapper = mountIt(given)
    await flushPromises()
    await button(wrapper, 'Change something', 1).trigger('click')
    await button(wrapper, 'Keep more').trigger('click')
    await wrapper.find('textarea').setValue('I liked this part')
    await button(wrapper, 'Add this change').trigger('click')
    await flushPromises()
    expect(given.note).toHaveBeenCalledWith(
      expect.objectContaining({ section: 2, kind: 'keep_more', text: 'I liked this part' }),
    )
    expect(wrapper.text()).toContain('No price')
    expect(button(wrapper, 'Send my changes').attributes('disabled')).toBeUndefined()
    await button(wrapper, 'Send my changes').trigger('click')
    expect(given.send).toHaveBeenCalled()
  })

  it('sends a heading with the new words only', async () => {
    const given = door(review())
    const wrapper = mountIt(given)
    await flushPromises()
    await button(wrapper, 'Change something', 0).trigger('click')
    await wrapper.find('input').setValue('Welcome, friends')
    await button(wrapper, 'Use this heading').trigger('click')
    await flushPromises()
    expect(given.note).toHaveBeenCalledWith(
      expect.objectContaining({ kind: 'heading', heading_new: 'Welcome, friends' }),
    )
  })

  it('closes when all is approved', async () => {
    const given = door(review({ state: 'approved' }))
    const wrapper = mountIt(given)
    await flushPromises()
    expect(wrapper.text()).toContain('All approved')
    expect(wrapper.text()).not.toContain('Looks good')
  })
})
