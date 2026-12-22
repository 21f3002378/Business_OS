import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { listPacks } from '@/api/skillPacks.js'
import SkillPacks from '@/components/people/SkillPacks.vue'

vi.mock('@/api/skillPacks.js', () => ({ listPacks: vi.fn() }))

beforeEach(() => {
  vi.resetAllMocks()
  vi.useFakeTimers()
})
afterEach(() => vi.useRealTimers())

describe('skill packs', () => {
  it('offers the packs of a job title and gives the words on one click', async () => {
    listPacks.mockResolvedValue({
      packs: [{ key: 'python_backend', label: 'Python backend', words: ['Python', 'SQL'] }],
    })
    const wrapper = mount(SkillPacks, {
      props: { title: 'Backend developer' },
      global: { plugins: [PrimeVue] },
    })
    await vi.advanceTimersByTimeAsync(400)
    await flushPromises()

    await wrapper.find('button').trigger('click')
    expect(wrapper.emitted('pick')[0]).toEqual([['Python', 'SQL']])
  })

  it('asks nothing for a very short title', async () => {
    mount(SkillPacks, { props: { title: 'ab' }, global: { plugins: [PrimeVue] } })
    await vi.advanceTimersByTimeAsync(400)

    expect(listPacks).not.toHaveBeenCalled()
  })
})
