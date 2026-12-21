import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { decide } from '@/api/approvals.js'
import { ApiError } from '@/api/client.js'
import { getOrgGraph } from '@/api/companies.js'
import ApprovalCard from '@/components/home/ApprovalCard.vue'
import { useOrgStore } from '@/stores/org.js'
import { useSessionStore } from '@/stores/session.js'

import {
  makeApproval,
  makeHire,
  makeInvoiceRequest,
  makeQuoteRequest,
  makeReminders,
  ME,
  ORG_GRAPH,
} from '../helpers.js'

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
    ['outdated', { reason: 'The price of wax changed.' }, 'Something changed in the meantime. Nothing was ordered. The price of wax'],
    ['expired', {}, 'Nobody answered in time.'],
    ['by_rule', {}, 'This was done because your rule allows it.'],
  ])('says what became of a request that is %s', (status, changes, sentence) => {
    show(makeApproval({ status, ...changes }))

    expect(text()).toContain(sentence)
    expect(button('Approve')).toBeUndefined()
  })

  it('does not say that somebody asks when it was done alone', () => {
    show(makeApproval({ status: 'by_rule' }))

    expect(text()).toContain('Aditi did this without asking')
    expect(text()).not.toContain('Aditi asks you')
  })
})

describe('somebody to hire', () => {
  it('shows the whole job before the owner decides', () => {
    show(makeHire())

    for (const part of [
      'Hire Priya as Payments Clerk.',
      'Make sure customers pay what they owe.',
      'Payment reminders',
      'Every Monday at 9:00',
      'Rohan (Finance Manager)',
      'See which customers owe money',
      'Only with your yes',
      'Sending messages. You send them yourself.',
      'Remind 1 customer to pay ₹500.',
      'Nothing was saved or sent.',
      'Priya starts on probation',
    ]) {
      expect(text()).toContain(part)
    }
    expect(text()).not.toContain('orders')
    expect(button('Approve')).toBeUndefined()
  })

  it('names the part of the wish that nobody can do, and practice that failed', () => {
    const [trial] = makeHire().card.practice
    show(
      makeHire(
        {},
        {
          cannot: ['call the customers'],
          notes: ['Isha does this already.'],
          practice: [{ ...trial, ok: false, says: 'The AI service is busy.', result: null }],
        },
      ),
    )

    expect(text()).toContain('Nobody can do this part of your wish yet:call the customers')
    expect(text()).toContain('Isha does this already.')
    expect(text()).toContain('This did not work. The AI service is busy.')
    expect(button('See the result')).toBeUndefined()
    expect(button('Hire Priya')).toBeTruthy()
  })

  it('opens the result of the practice, without a button to copy', async () => {
    show(makeHire())
    expect(text()).not.toContain('Hello Meera')

    await click('See the result')

    expect(text()).toContain('Hello Meera, ₹500 is late.')
    expect(button('Copy')).toBeUndefined()
  })

  it('hires once for a double click, and reads the team again', async () => {
    let answer
    decide.mockReturnValue(new Promise((resolve) => (answer = resolve)))
    show(makeHire())
    const hire = button('Hire Priya').element
    const asked = getOrgGraph.mock.calls.length

    hire.click()
    hire.click()
    answer(makeHire({ status: 'approved' }))
    await flushPromises()

    expect(decide).toHaveBeenCalledTimes(1)
    expect(getOrgGraph.mock.calls.length).toBe(asked + 1)
  })

  it('says no, or asks for a change, in words about hiring', async () => {
    show(makeHire())
    await click('Change')
    expect(text()).toContain('For example: “only on Mondays”.')
    await click('Back')
    await click('No')
    expect(button('Hire nobody')).toBeTruthy()

    wrapper.unmount()
    show(makeHire({ status: 'rejected' }))
    expect(text()).toContain('You said no. Nobody was hired.')
  })
})

describe('reminders to send', () => {
  const copied = vi.fn()
  beforeEach(() => {
    copied.mockReset()
    vi.stubGlobal('navigator', { ...navigator, clipboard: { writeText: copied } })
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.useRealTimers()
  })

  it('copies exactly the text on screen and says that the owner sends it', async () => {
    copied.mockResolvedValue()
    // The days late are counted today (S29-12): the day the fixture was made
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date(2026, 11, 13, 12))
    show(makeReminders())
    expect(text()).toContain('Not paid since 23 Nov 2026: 5 days later than agreed.')
    expect(text()).toContain('you copy the texts and send them yourself')

    await click('Copy')

    expect(copied).toHaveBeenCalledWith(wrapper.find('blockquote').element.textContent)
    expect(copied).toHaveBeenCalledWith('Hello Meera, ₹500 is late.')
    expect(text()).toContain('Now send it to Meera.')
  })

  it('tells what to do when the browser does not allow copying', async () => {
    copied.mockRejectedValue(new Error('no'))
    show(makeReminders())

    await click('Copy')

    expect(text()).toContain('Please select the text and copy it yourself.')
    expect(button('Copied')).toBeUndefined()
  })

  it('keeps the texts after a yes, but not after a no', () => {
    show(makeReminders({ status: 'approved', outcome: { headline: '1 reminder is ready.' } }))
    expect(button('Copy')).toBeTruthy()
    wrapper.unmount()

    show(makeReminders({ status: 'rejected' }))
    expect(text()).toContain('You said no. No reminder was noted.')
    expect(button('Copy')).toBeUndefined()
  })

  it('says how many come next time', () => {
    show(makeReminders({}, { later: 2 }))
    expect(text()).toContain('2 more customers are late. They come next time.')
  })
})

describe('a quote', () => {
  it('shows every line, the total, the parts, the letter, and what has no price', async () => {
    show(makeQuoteRequest())

    for (const part of [
      'Quote for Green Leaf Cafe: ₹1,15,000.',
      'Website page',
      '7 pages',
      'Social media',
      '3 months',
      'Before the start',
      '₹38,334',
      '29 Dec 2026',
      'Hello Green Leaf Cafe,',
    ]) {
      expect(text()).toContain(part)
    }
    expect(wrapper.find('.warnings').text()).toContain('no price for this: "photos of our food"')
    // Nothing goes out before the yes
    expect(button('Copy')).toBeUndefined()

    expect(text()).not.toContain('Can you also take photos')
    await click('What did the client write?')
    expect(text()).toContain('Can you also take photos of our food?')
  })

  it('shows a discount as its own line', () => {
    show(
      makeQuoteRequest(
        {},
        { discount_percent: 10, discount_minor: 1150000, total_minor: 10350000 },
      ),
    )
    expect(text()).toContain('10%')
    expect(text()).toContain('₹11,500')
    expect(text()).toContain('₹1,03,500')
  })

  it('can be copied after the yes', async () => {
    const writeText = vi.fn().mockResolvedValue()
    vi.stubGlobal('navigator', { clipboard: { writeText } })
    show(makeQuoteRequest({ status: 'approved', outcome: { headline: 'Quote 3 is ready.' } }))

    await click('Copy')

    expect(writeText).toHaveBeenCalledWith('Hello Green Leaf Cafe,\n\nTotal: ₹1,15,000')
    vi.unstubAllGlobals()
  })

  it('says what did not happen after a no', () => {
    show(makeQuoteRequest({ status: 'rejected' }))
    expect(text()).toContain('You said no')
    expect(button('Copy')).toBeUndefined()
  })
})

describe('an invoice', () => {
  it('has only a yes and a no, and gets its number with the yes', () => {
    show(makeInvoiceRequest())

    expect(text()).toContain('₹38,333 of ₹1,15,000')
    expect(text()).toContain('28 Dec 2026')
    expect(button('Approve')).toBeTruthy()
    expect(button('Change')).toBeUndefined()
    expect(button('Copy')).toBeUndefined()
  })

  it('shows the text with the number after the yes', () => {
    const outcome = { headline: 'Invoice 4 is ready.', number: 4, text: 'Invoice 4\nTest Studio' }
    show(makeInvoiceRequest({ status: 'approved', outcome }))

    expect(wrapper.find('blockquote').text()).toBe('Invoice 4\nTest Studio')
    expect(button('Copy')).toBeTruthy()
  })
})
