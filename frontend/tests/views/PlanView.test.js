import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import {
  createFromPlan,
  describeAgain,
  getPlan,
  goOnByHand,
  sendAnswers,
  throwAway,
} from '@/api/builder.js'
import { ApiError } from '@/api/client.js'
import { useSessionStore } from '@/stores/session.js'
import PlanView from '@/views/PlanView.vue'

import { ME } from '../helpers.js'
import { COMPANY, makePlan, PROPOSAL, QUESTIONS } from '../plans.js'

vi.mock('@/api/builder.js', () => ({
  getPlan: vi.fn(),
  describeAgain: vi.fn(),
  goOnByHand: vi.fn(),
  sendAnswers: vi.fn(),
  createFromPlan: vi.fn(),
  throwAway: vi.fn(),
}))

let wrapper
let router
let session

beforeEach(() => {
  vi.resetAllMocks()
  vi.useFakeTimers()
  localStorage.clear()
  sessionStorage.clear()
  newPage()
})

afterEach(() => {
  wrapper?.unmount()
  vi.useRealTimers()
})

/** A fresh page, as after a reload. */
function newPage() {
  setActivePinia(createPinia())
  session = useSessionStore()
  session.user = ME.user
  session.memberships = ME.memberships
  session.drafts = [{ company_id: 'c-draft', description: 'Pots', is_sample: true }]
}

async function open(plan) {
  getPlan.mockResolvedValue(plan)
  const page = { template: '<p>page</p>' }
  router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/company', name: 'company', component: page },
      { path: '/new-company', name: 'new-company', component: page },
      { path: '/new-company/:companyId', name: 'plan', component: page },
    ],
  })
  await router.push('/new-company/c-draft')
  wrapper = mount(PlanView, { global: { plugins: [PrimeVue, router] } })
  await flushPromises()
}

const button = (label) => wrapper.findAll('button').find((each) => each.text() === label)
const press = async (label) => {
  await button(label).trigger('click')
  await flushPromises()
}

describe('from the description to the company', () => {
  it('waits while the text is read, and then shows the questions by itself', async () => {
    await open(makePlan())
    expect(wrapper.text()).toContain('Aditi is reading this.')

    getPlan.mockResolvedValue(makePlan({ state: 'questions', questions: QUESTIONS }))
    await vi.advanceTimersByTimeAsync(1_500)

    expect(wrapper.text()).toContain('2 questions are open:')
    expect(wrapper.text()).toContain('Do you bring things?')
  })

  it('leads to the boxes when the AI is busy', async () => {
    await open(makePlan({ state: 'waiting', problem: 'The AI service is busy.' }))
    expect(wrapper.text()).toContain('The AI service is busy.')
    goOnByHand.mockResolvedValue(
      makePlan({ state: 'questions', by_hand: true, questions: QUESTIONS }),
    )

    await press('Go on without the AI')

    expect(wrapper.text()).toContain('Tick what is true for your business.')
    expect(wrapper.findAll('input[type=checkbox]')).toHaveLength(2)
  })

  it('asks for more words when the text says too little', async () => {
    await open(makePlan({ state: 'unclear' }))
    describeAgain.mockResolvedValue(makePlan())

    await wrapper.get('textarea').setValue('We bake bread and bring it to shops in the morning.')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(describeAgain).toHaveBeenCalledWith(
      'c-draft',
      'We bake bread and bring it to shops in the morning.',
    )
    expect(wrapper.text()).toContain('Aditi is reading this.')
  })

  it('wants every question answered, and keeps the answers over a reload', async () => {
    const plan = makePlan({ state: 'questions', questions: QUESTIONS })
    await open(plan)
    const radios = () => wrapper.findAll('input[type=radio]')
    await radios()[0].setValue()
    await wrapper.get('form').trigger('submit')
    expect(wrapper.text()).toContain('Please answer every question')
    expect(sendAnswers).not.toHaveBeenCalled()

    wrapper.unmount()
    newPage()
    await open(plan)
    await radios()[3].setValue()
    sendAnswers.mockResolvedValue(makePlan({ state: 'proposal', proposal: PROPOSAL }))
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(sendAnswers).toHaveBeenCalledWith('c-draft', {
      'department:delivery': true,
      'limit:children': false,
    })
    expect(wrapper.text()).toContain('This is your company')
  })

  it('shows the company of another tab when it is created already', async () => {
    session.memberships = [...ME.memberships, { company_id: 'c-draft', packs: [], role: 'owner' }]
    await open(makePlan({ state: 'created' }))
    expect(router.currentRoute.value.name).toBe('company')
    expect(session.currentCompanyId).toBe('c-draft')
  })

  it('throws the description away only after a second question', async () => {
    await open(makePlan())
    await press('Throw away')
    expect(throwAway).not.toHaveBeenCalled()
    await press('Yes, throw it away')
    expect(throwAway).toHaveBeenCalledWith('c-draft')
    expect(session.drafts).toEqual([])
    expect(router.currentRoute.value.name).toBe('new-company')
  })
})

describe('the proposal', () => {
  const plan = makePlan({ state: 'proposal', proposal: PROPOSAL, questions: QUESTIONS })
  const name = () => wrapper.get('input[autocomplete=organization]')

  it('names the parts, the reasons, the limits and what nobody can do yet', async () => {
    await open(plan)

    expect(wrapper.text()).toContain('Teaches: pottery classes')
    expect(wrapper.text()).toContain('You wrote: “we keep wet clay”')
    expect(wrapper.text()).toContain('No AI employee can do this work yet: Sales, Inventory, Classes')
    expect(wrapper.text()).toContain('You also use Instagram.')
    const limits = wrapper
      .findAll('section')
      .find((each) => each.find('h2').text() === 'What no AI employee may ever do here')
    expect(limits.text()).toContain('Only you decide.')
    expect(limits.findAll('button, input')).toHaveLength(0)
  })

  it('says what is lost with a department before it is created', async () => {
    await open(plan)
    const box = (text) =>
      wrapper
        .findAll('.check-field')
        .find((each) => each.text().startsWith(text))
        .get('input')

    expect(box('Finance').element.disabled).toBe(true)
    await box('Procurement').setValue(false)

    expect(wrapper.text()).toContain('Without Procurement: Nobody prepares restocks.')
    expect(wrapper.text()).toContain('No Procurement Manager')
  })

  it('creates once what is on the screen, and shows the company', async () => {
    await open(plan)
    await wrapper.get('form').trigger('submit')
    expect(wrapper.text()).toContain('Give your company a name.')

    let answer
    createFromPlan.mockReturnValue(new Promise((resolve) => (answer = resolve)))
    await name().setValue('Meera’s Pottery')
    await wrapper.get('input[aria-label="Name of the CEO"]').setValue('Kavya')
    await wrapper.get('form').trigger('submit')
    await wrapper.get('form').trigger('submit')
    answer(COMPANY)
    await flushPromises()

    expect(createFromPlan).toHaveBeenCalledTimes(1)
    const [companyId, chosen] = createFromPlan.mock.calls[0]
    expect(companyId).toBe('c-draft')
    expect(chosen.names.ceo).toBe('Kavya')
    expect(session.currentCompanyId).toBe('c-draft')
    expect(session.drafts).toEqual([])
    expect(router.currentRoute.value.name).toBe('company')
  })

  it('keeps the changes over a reload, and shows what the server refuses', async () => {
    await open(plan)
    await name().setValue('Meera’s Pottery')
    wrapper.unmount()
    newPage()
    await open(plan)
    expect(name().element.value).toBe('Meera’s Pottery')

    createFromPlan.mockRejectedValue(new ApiError(422, 'same_name', 'Two people are called Neha.'))
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(wrapper.text()).toContain('Two people are called Neha.')
  })

  it('goes back to the answers', async () => {
    await open(plan)
    await press('Change my answers')
    expect(wrapper.text()).toContain('Do children come to you?')
    await press('Back')
    expect(wrapper.text()).toContain('This is your company')
  })
})
