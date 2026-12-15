import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { chooseStage, getFirstSteps } from '@/api/firstSteps.js'
import FirstStepsCard from '@/components/home/FirstStepsCard.vue'

vi.mock('@/api/firstSteps.js', () => ({ getFirstSteps: vi.fn(), chooseStage: vi.fn() }))

const steps = (done) =>
  ['Your customers', 'Your prices', 'Your people'].map((title, i) => ({
    key: String(i),
    title,
    help: '',
    page: 'home',
    done: i < done,
  }))

async function show(found) {
  getFirstSteps.mockResolvedValue(found)
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/first-steps', name: 'first-steps', component: { template: '<p />' } }],
  })
  const wrapper = mount(FirstStepsCard, {
    props: { companyId: 'c1' },
    global: { plugins: [PrimeVue, router] },
  })
  await flushPromises()
  return wrapper
}

beforeEach(() => vi.resetAllMocks())

describe('FirstStepsCard', () => {
  it('asks whether the owner sells already, before there is a list', async () => {
    const wrapper = await show({ active: true, stage: null, stages: { start: 'No', runs: 'Yes' }, steps: [] })
    chooseStage.mockResolvedValue({ active: true, stage: 'runs', stages: {}, steps: steps(0), next: steps(0)[0] })
    await wrapper.findAll('button')[1].trigger('click')
    expect(chooseStage).toHaveBeenCalledWith('c1', 'runs')
  })

  it('says how far the list is and what comes next', async () => {
    const list = steps(1)
    const wrapper = await show({ active: true, stage: 'runs', stages: {}, steps: list, next: list[1] })
    expect(wrapper.text()).toContain('1 of 3 done.')
    expect(wrapper.text()).toContain('Next: your prices')
  })

  it('shows nothing for a company without a list', async () => {
    const wrapper = await show({ active: false, stage: null, stages: {}, steps: [] })
    expect(wrapper.find('section').exists()).toBe(false)
  })
})
