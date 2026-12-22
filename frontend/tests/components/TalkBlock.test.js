import { mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { describe, expect, it } from 'vitest'

import TalkBlock from '@/components/clients/TalkBlock.vue'

const talk = (more = {}) => ({
  how: 'tracks',
  speakers: [
    { key: 'T1', name: 'Vikram', share: 0.52 },
    { key: 'T2', name: 'Asha', share: 0.48 },
  ],
  overlap_seconds: 3,
  may_swap: true,
  cameras: [],
  notes: null,
  sound_only: false,
  clip_order_id: null,
  ...more,
})

const mountIt = (props) =>
  mount(TalkBlock, {
    props: { talk: talk(), ...props },
    global: { plugins: [PrimeVue], stubs: { RouterLink: { template: '<a><slot /></a>' } } },
  })

describe('TalkBlock', () => {
  it('shows who speaks, how it was found and the shares', () => {
    const wrapper = mountIt()
    const text = wrapper.text()
    expect(wrapper.findAll('input').map((each) => each.element.value)).toEqual(['Vikram', 'Asha'])
    expect(text).toContain('52%')
    expect(text).toContain("Found from the loudness of each person's sound file.")
    expect(text).toContain('Two spoke at once for 3.0 s.')
  })

  it('swaps the names only after a change, and says which', async () => {
    const wrapper = mountIt()
    expect(wrapper.text()).not.toContain('Save the names')
    const [first, second] = wrapper.findAll('input')
    await first.setValue('Asha')
    await second.setValue('Vikram')
    await wrapper.find('button').trigger('click')
    expect(wrapper.emitted('rename')[0][0]).toEqual({ T1: 'Asha', T2: 'Vikram' })
  })

  it('shows names as words, not inputs, once the plan is approved', () => {
    const wrapper = mountIt({ talk: talk({ may_swap: false }) })
    expect(wrapper.findAll('input')).toHaveLength(0)
    expect(wrapper.text()).toContain('Asha')
  })

  it('shows cameras, notes and the link to the clip order', () => {
    const wrapper = mountIt({
      talk: talk({
        cameras: [
          { file_id: 'f1', who: 'Vikram', in_step: true, starts_at: 0 },
          { file_id: 'f2', who: 'wide', in_step: false, starts_at: null },
        ],
        notes: { summary: 'Two people talk.', points: ['One', 'Two'] },
        clip_order_id: 'c9',
      }),
    })
    const text = wrapper.text()
    expect(text).toContain('in step with the sound')
    expect(text).toContain('not in step, so it is not used')
    expect(text).toContain('Two people talk.')
    expect(text).toContain('Short clips from this talk')
  })

  it('says it when a talk is sound only', () => {
    expect(mountIt({ talk: talk({ sound_only: true }) }).text()).toContain('Sound only')
  })
})
