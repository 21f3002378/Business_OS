import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { decide } from '@/api/approvals.js'
import { ApiError } from '@/api/client.js'
import { getOrgGraph } from '@/api/companies.js'
import ApprovalCard from '@/components/ApprovalCard.vue'
import { useOrgStore } from '@/stores/org.js'
import { useSessionStore } from '@/stores/session.js'

import { makeApproval, ME, ORG_GRAPH } from '../helpers.js'

vi.mock('@/api/approvals.js', () => ({ decide: vi.fn() }))
vi.mock('@/api/companies.js', () => ({ getOrgGraph: vi.fn() }))

let wrapper

beforeEach(async () => {
  vi.resetAllMocks()
  localStorage.clear()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = ME.user
  session.memberships = ME.memberships
  getOrgGraph.mockResolvedValue(ORG_GRAPH)
  await useOrgStore().load('c-sample')
})

afterEach(() => wrapper?.unmount())

function show(approval = makeApproval()) {
  wrapper = mount(ApprovalCard, {
    props: { companyId: 'c-sample', approval },
    attachTo: document.body,
    global: { plugins: [PrimeVue] },
  })
}

const text = () => wrapper.text().replace(/\s+/g, ' ')
const button = (label) => wrapper.findAll('button').find((b) => b.text() === label)

async function click(label) {
  await button(label).trigger('click')
  await flushPromises()
}

describe('what the owner reads before deciding', () => {
  it('shows exactly what is bought, from whom, when it comes and what is left', () => {
    show()

    for (const part of [
      'I recommend ordering wax and jars for ₹404.50.',
      'Aditi asks you',
      'Deccan Wax',
      'Arrives by 18 Dec 2026',
      '12.5 kg at ₹24.04',
      '104 pcs at ₹1',
      'Held for customers',
      '−₹200',
      'Left for the business',
      '₹395.50',
      'you still place the orders with the suppliers yourself',
    ]) {
      expect(text()).toContain(part)
    }
    // Nothing is promised to others, so there is no row for it
    expect(text()).not.toContain('Already promised')
  })

  it('puts limits and warnings where they are seen, and missing money in words', () => {
    const { money } = makeApproval().card
    show(
      makeApproval(
        {},
        {
          over_limit: ['₹404.50 is above your limit of ₹300.'],
          warnings: ['₹50 is missing.'],
          money: { ...money, left_minor: -5000 },
        },
      ),
    )

    expect(wrapper.find('.warnings').text()).toContain('above your limit')
    expect(wrapper.find('.warnings').text()).toContain('₹50 is missing.')
    expect(wrapper.find('.left').text()).toContain('Missing')
    expect(wrapper.find('.left').text()).toContain('₹50')
  })

  it('tells why when asked, and opens the work behind it', async () => {
    show()
    expect(text()).not.toContain('Soy wax lasts 6 days.')

    await click('Why?')

    expect(text()).toContain('Soy wax lasts 6 days.')
    await click('Isha, Inventory Manager')
    expect(wrapper.emitted('open')).toEqual([['t1']])
  })
})

describe('a new version after a change', () => {
  it('says what was asked and what is different now', () => {
    show(
      makeApproval(
        { round: 2 },
        {
          because: 'You asked: "Only half the wax"',
          changes: ['Soy wax: 12.5 kg instead of 25 kg.'],
          question: null,
        },
      ),
    )

    expect(text()).toContain('This is a new version of an earlier request.')
    expect(text()).toContain('You asked: "Only half the wax"')
    expect(text()).toContain('Soy wax: 12.5 kg instead of 25 kg.')
  })

  it('asks again when the words were not clear', () => {
    show(
      makeApproval(
        { round: 2 },
        { because: 'You asked: "Hmm"', changes: [], question: 'I am not sure what to change.' },
      ),
    )

    expect(text()).toContain('You asked: "Hmm"')
    expect(text()).toContain('I am not sure what to change.')
    expect(button('Change')).toBeTruthy()
  })
})

describe('deciding', () => {
  it('sends one decision for a double click', async () => {
    let answer
    decide.mockReturnValue(new Promise((resolve) => (answer = resolve)))
    show()
    const approve = button('Approve').element

    approve.click()
    approve.click()
    await flushPromises()

    expect(decide).toHaveBeenCalledTimes(1)
    expect(decide).toHaveBeenCalledWith('c-sample', 'a1', 'approve', undefined)
    expect(button('Reject').element.disabled).toBe(true)
    answer(makeApproval({ status: 'approved' }))
    await flushPromises()
    expect(wrapper.emitted('decided')).toHaveLength(1)
  })

  it('rejects only after a second click, with or without a reason', async () => {
    decide.mockResolvedValue(makeApproval({ status: 'rejected' }))
    show()

    await click('Reject')
    expect(decide).not.toHaveBeenCalled()
    await wrapper.find('textarea').setValue('  Too much ')
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(decide).toHaveBeenCalledWith('c-sample', 'a1', 'reject', 'Too much')
  })

  it('needs words for a change', async () => {
    decide.mockResolvedValue(makeApproval({ status: 'changed' }))
    show()
    await click('Change')

    await wrapper.find('form').trigger('submit')
    expect(text()).toContain('Say what should be different.')
    expect(decide).not.toHaveBeenCalled()

    await wrapper.find('textarea').setValue('Only half the wax')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(decide).toHaveBeenCalledWith('c-sample', 'a1', 'change', 'Only half the wax')
  })

  it('goes back without deciding', async () => {
    show()
    await click('Reject')
    await click('Back')

    expect(button('Approve')).toBeDefined()
    expect(decide).not.toHaveBeenCalled()
  })

  it('explains a request that was decided in another window, and asks for the newest state', async () => {
    decide.mockRejectedValue(new ApiError(409, 'already_decided', 'You already said no to this.'))
    show()

    await click('Approve')

    expect(text()).toContain('You already said no to this.')
    expect(wrapper.emitted('decided')).toEqual([[null]])
  })

  it('stays open when the server cannot be reached', async () => {
    decide.mockRejectedValue(new ApiError(0, 'network_error', 'Cannot be reached.'))
    show()

    await click('Approve')

    expect(text()).toContain('Cannot be reached.')
    expect(wrapper.emitted('decided')).toBeUndefined()
    expect(button('Approve').element.disabled).toBe(false)
  })

  it('offers staff no button', () => {
    useSessionStore().selectCompany('c-real')
    show()

    expect(button('Approve')).toBeUndefined()
  })
})

describe('after the decision', () => {
  it.each([
    ['approved', { outcome: { headline: 'Ordered 2 items.' } }, 'You approved this. Ordered 2 items.'],
    ['rejected', { reason: 'Too much' }, 'You said no. Nothing was ordered. Too much'],
    ['rejected', {}, 'You said no. Nothing was ordered.'],
    ['outdated', { reason: 'The price of wax changed.' }, 'nothing was ordered. The price of wax'],
    ['expired', {}, 'Nobody answered in time.'],
    ['by_rule', {}, 'This was done because your rule allows it.'],
  ])('says what became of a request that is %s', (status, changes, sentence) => {
    show(makeApproval({ status, ...changes }))

    expect(text()).toContain(sentence)
    expect(button('Approve')).toBeUndefined()
  })
})
