import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { decide } from '@/api/approvals.js'
import { ApiError } from '@/api/client.js'
import { getOrgGraph } from '@/api/companies.js'
import { dismissTask, getTask, markTask, retryTask } from '@/api/tasks.js'
import TaskDrawer from '@/components/home/TaskDrawer.vue'
import { useSessionStore } from '@/stores/session.js'

import { makeApproval, makeTask, ME, MONEY_REPORT, ORG_GRAPH, REPORT, RUN } from '../helpers.js'

vi.mock('@/api/companies.js', () => ({ getOrgGraph: vi.fn() }))
vi.mock('@/api/approvals.js', () => ({ decide: vi.fn(), listWaitingApprovals: vi.fn() }))
vi.mock('@/api/tasks.js', () => ({
  dismissTask: vi.fn(),
  getTask: vi.fn(),
  markTask: vi.fn(),
  retryTask: vi.fn(),
  listTasks: vi.fn(),
}))

let wrapper

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = ME.user
  session.memberships = ME.memberships
  getOrgGraph.mockResolvedValue(ORG_GRAPH)
})

afterEach(() => {
  wrapper?.unmount()
  vi.useRealTimers()
})

const detail = (changes = {}) => ({ ...makeTask(), result: REPORT, runs: [RUN], ...changes })
const stuck = (changes = {}) =>
  detail({
    status: 'needs_help',
    status_reason: 'It did not finish.',
    result: null,
    headline: null,
    ...changes,
  })

async function open(task) {
  if (task) getTask.mockResolvedValue(task)
  wrapper = mount(TaskDrawer, {
    props: { companyId: 'c-sample', taskId: 't1' },
    attachTo: document.body,
    global: { plugins: [PrimeVue] },
  })
  await flushPromises()
}

const text = () => document.querySelector('.p-drawer').textContent.replace(/\s+/g, ' ')
const button = (label) =>
  [...document.querySelectorAll('.p-drawer button')].find((b) => b.textContent.trim() === label)

async function click(label) {
  button(label).click()
  await flushPromises()
}

describe('a finished report', () => {
  it('shows the sentences and the calculated tables', async () => {
    await open(detail({ because: 'Every Monday at 8:00' }))

    expect(getTask).toHaveBeenCalledWith('c-sample', 't1')
    expect(text()).toContain('Started by: Every Monday at 8:00.')
    expect(text()).toContain('Soy wax lasts 6 days.')
    expect(text()).toContain('It stops the rose candle first.')
    expect(text()).toContain('18.25 kg left. Reorder at 14 days. 50 kg on order, expected 16 Dec 2026.')
    expect(text()).toContain('1,101 pcs')
    expect(text()).toContain('Soy wax and Lid')
    expect(text()).toContain('Glass jar (not used lately)')
    expect(text()).not.toContain('plain summary')
    expect(button('Try again')).toBeUndefined()
  })

  it('says which version of the post did it, under the title (S47-02)', async () => {
    await open(detail({ version_line: 'Version 1 of your own post, tested with your 5 examples on 23 Dec' }))
    expect(document.querySelector('.p-drawer .version-line').textContent.trim()).toBe(
      'Version 1 of your own post, tested with your 5 examples on 23 Dec',
    )
  })

  it('shows no version line when the task has none', async () => {
    await open(detail({ version_line: null }))
    expect(document.querySelector('.p-drawer .version-line')).toBeNull()
  })

  it('says when the words are not the AI’s', async () => {
    await open(detail({ result: { ...REPORT, words_by: 'code' } }))
    expect(text()).toContain('you see a plain summary instead')
  })

  it('does not blame the AI when there was nothing to check', async () => {
    const nothing = { ...REPORT, to_reorder: [], enough: [], can_make: [], words_by: 'code' }
    await open(detail({ result: nothing }))
    expect(text()).not.toContain('plain summary')
  })

  it('shows the steps only when asked', async () => {
    await open(detail())
    expect(text()).not.toContain('Asked the AI model')

    await click('Show details')

    expect(text()).toContain('Asked the AI model some-model, 4.2 s')
    expect(text()).toContain('This model did not answer. Transient: 503')
    expect(text()).toContain('the number 9 is wrong.')
    expect(text()).toContain('5,706 tokens, worth about $0.0096.')
  })

  it('shows staff no cost', async () => {
    await open(detail({ runs: [{ ...RUN, cost_micros: null }] }))
    await click('Show details')
    expect(text()).toContain('5,706 tokens.')
    expect(text()).not.toContain('$')
  })

  it('shows the headline of a result it has no page for', async () => {
    await open(detail({ type: 'new.kind', result: { headline: 'All good.' }, headline: 'All good.' }))
    expect(text()).toContain('All good.')
  })
})

describe('a task that is not finished', () => {
  it('follows a running task until it is done', async () => {
    vi.useFakeTimers()
    await open(detail({ status: 'running', result: null, headline: null }))
    expect(text()).toContain('Isha is working on it now.')

    getTask.mockResolvedValue(detail())
    await vi.advanceTimersByTimeAsync(3000)
    await flushPromises()
    expect(text()).toContain('Soy wax lasts 6 days.')

    await vi.advanceTimersByTimeAsync(60_000)
    expect(getTask).toHaveBeenCalledTimes(2)
  })

  it('stops following a running task when the drawer is closed', async () => {
    vi.useFakeTimers()
    await open(detail({ status: 'running', result: null }))

    await wrapper.setProps({ taskId: null })
    await vi.advanceTimersByTimeAsync(60_000)

    expect(getTask).toHaveBeenCalledTimes(1)
  })

  it('says why it needs help and tries again', async () => {
    await open(stuck())
    expect(text()).toContain('Isha could not finish this. It did not finish.')
    getTask.mockResolvedValue(stuck({ status: 'ready', status_reason: null }))

    await click('Try again')

    expect(retryTask).toHaveBeenCalledWith('c-sample', 't1')
    expect(text()).toContain('Isha is about to start.')
    expect(button('Try again')).toBeUndefined()
  })

  it('shows why it could not be tried again', async () => {
    await open(stuck())
    retryTask.mockRejectedValue(new ApiError(409, 'cannot_run', 'This is not part of the job.'))

    await click('Try again')

    expect(text()).toContain('This is not part of the job.')
  })

  it('offers staff no button, because the API would refuse', async () => {
    useSessionStore().selectCompany('c-real')
    await open(stuck())
    expect(button('Try again')).toBeUndefined()
  })
})

describe('work that several people do together', () => {
  const restock = (changes = {}) =>
    detail({
      type: 'inv.restock',
      title: 'Restock',
      member_id: 'ceo',
      result: null,
      headline: null,
      approval: null,
      parts: [
        makeTask({ id: 'p1' }),
        makeTask({ id: 'p2', title: 'Purchase plan', status: 'running', headline: null }),
      ],
      ...changes,
    })

  it('says who works on which part, and opens it', async () => {
    await open(restock({ status: 'waiting_children' }))

    expect(text()).toContain('With colleagues')
    expect(text()).toContain('Aditi gave this to colleagues and waits for their answers.')
    expect(text()).toContain('Soy wax lasts 6 days.')
    expect(text()).toContain('Isha is working on it now.')
    await click('Purchase plan')
    expect(wrapper.emitted('open')).toEqual([['p2']])
  })

  it('shows the request, and what it became after the decision', async () => {
    await open(restock({ status: 'waiting_approval', approval: makeApproval() }))
    expect(text()).toContain('I recommend ordering wax and jars')
    expect(button('Approve')).toBeDefined()
    getTask.mockResolvedValue(
      restock({
        status: 'done',
        approval: makeApproval({ status: 'approved', outcome: { headline: 'Ordered 2 items.' } }),
      }),
    )
    decide.mockResolvedValue(makeApproval({ status: 'approved' }))

    await click('Approve')

    expect(text()).toContain('You approved this. Ordered 2 items.')
    expect(button('Approve')).toBeUndefined()
  })

  it('dismisses what nobody wants any more', async () => {
    await open(stuck())
    getTask.mockResolvedValue(
      stuck({ status: 'cancelled', status_reason: 'Dismissed by the owner.' }),
    )

    await click('Dismiss')

    expect(dismissTask).toHaveBeenCalledWith('c-sample', 't1')
    expect(text()).toContain('This was cancelled. Dismissed by the owner.')
    expect(button('Dismiss')).toBeUndefined()
  })

  it('shows the purchase plan with the reasons', async () => {
    const { orders } = makeApproval().card
    const result = {
      day: '2026-12-13',
      currency: 'INR',
      cover_days: 30,
      headline: 'Wax runs out.',
      orders,
      total_minor: 40450,
      skipped: [{ name: 'Ribbon', reason: 'No active supplier has a price for it.' }],
      words_by: 'model',
    }
    await open(detail({ type: 'inv.restock_plan', result }))

    for (const part of [
      'The cheapest in time.',
      '12.5 kg at ₹24.04',
      '₹300.50',
      'Together₹404.50',
      'Ribbon. No active supplier has a price for it.',
      'lasts 30 days',
    ]) {
      expect(text()).toContain(part)
    }
  })

  it('shows the funds check, and nothing to count when nothing is bought', async () => {
    const { money } = makeApproval().card
    const result = {
      ...money,
      currency: 'INR',
      headline: 'There is enough.',
      advice: 'Fine.',
      words_by: 'model',
    }
    await open(detail({ type: 'fin.funds_check', result }))
    expect(text()).toContain('Left for the business₹395.50')
    expect(text()).toContain('A usual month costs ₹300')
    wrapper.unmount()

    await open(detail({ type: 'fin.funds_check', result: { ...result, purchase_minor: 0 } }))
    expect(text()).not.toContain('Left for the business')
  })
})

it('explains an error and loads again', async () => {
  getTask.mockRejectedValueOnce(new ApiError(404, 'task_not_found', 'We could not find that task.'))
  getTask.mockResolvedValueOnce(detail())
  await open()
  expect(text()).toContain('We could not find that task.')

  await click('Try again')

  expect(text()).toContain('Soy wax lasts 6 days.')
})

it('never shows one task under the address of another', async () => {
  await open(detail())
  getTask.mockReturnValue(new Promise(() => {}))

  await wrapper.setProps({ taskId: 't2' })
  await flushPromises()

  expect(text()).toContain('Loading the task...')
  expect(text()).not.toContain('Soy wax')
})

describe('a money report', () => {
  const report = (changes) =>
    detail({ type: 'fin.money_report', result: { ...MONEY_REPORT, ...changes } })

  it('shows the words and every amount behind them', async () => {
    await open(report())
    for (const part of [
      'You earned more than you spent.',
      'Ask Meera to pay.',
      'Sales₹1,200',
      'Nothing went out.',
      'Held for customers−₹400',
      'Free to spend₹2,600',
      'Meera₹500',
      '7 Dec 2026 to 13 Dec 2026',
    ]) {
      expect(text()).toContain(part)
    }
    expect(text()).not.toContain('Promised to suppliers')
  })

  it('calls missing money missing', async () => {
    await open(report({ free_minor: -10000 }))
    expect(text()).toContain('Missing₹100')
  })

  it('shows no empty tables for a company without money records', async () => {
    const nothing = { came_in: [], went_out: [], owing: [], cash_minor: 0, words_by: 'code' }
    await open(report({ ...nothing, headline: 'No money is written down yet.' }))
    expect(text()).toContain('No money is written down yet.')
    expect(text()).not.toContain('Came in')
    expect(text()).not.toContain('plain summary')
  })
})

describe('an answer to a wish that nobody can be hired for', () => {
  it('says why, and what is possible', async () => {
    await open(
      detail({
        type: 'org.hire',
        result: {
          outcome: 'refused',
          headline: 'I cannot hire anyone for this.',
          reason: 'Nobody here moves money.',
          cannot: ['pay my bills'],
          possible: ['Check the stock'],
          wish: 'someone who pays my bills',
        },
      }),
    )
    for (const part of [
      'I cannot hire anyone for this.',
      'Nobody here moves money.',
      'You wrote: “someone who pays my bills”',
      'What nobody can do yetpay my bills',
      'What you can hire somebody forCheck the stock',
    ]) {
      expect(text()).toContain(part)
    }
  })
})

describe('a morning brief', () => {
  it('shows the lists and numbers behind the words', async () => {
    await open(
      detail({
        type: 'org.morning_brief',
        result: {
          day: '2026-12-13',
          headline: 'Two things wait for you.',
          advice: 'Start with the orders.',
          words_by: 'model',
          waiting: { total: 7, first: [{ task_id: 'a', who: 'Aditi', text: 'Order wax.' }] },
          done: { total: 0, first: [] },
          numbers: [{ label: 'Cash on hand', value: '₹500', note: '₹200 of it is held' }],
        },
      }),
    )
    for (const part of [
      'Two things wait for you.',
      'Start with the orders.',
      'Aditi: Order wax.',
      'and 6 more',
      'Cash on hand₹500',
      '₹200 of it is held',
      'From your records on 13 Dec 2026.',
    ]) {
      expect(text()).toContain(part)
    }
    expect(text()).not.toContain('Finished since yesterday')
  })
})

describe('marking finished work', () => {
  it('marks as right with one click', async () => {
    await open(detail({ owner_mark: null, owner_note: null }))
    expect(text()).toContain('Was this good work?')
    getTask.mockResolvedValue(detail({ owner_mark: 'right', owner_note: null }))

    await click('Right')

    expect(markTask).toHaveBeenCalledWith('c-sample', 't1', 'right', undefined)
    expect(text()).toContain('You marked this as right.')
    expect(button('Right')).toBeUndefined()
  })

  it('needs a reason for wrong', async () => {
    await open(detail({ owner_mark: null, owner_note: null }))
    await click('Wrong')
    await click('Mark as wrong')
    expect(text()).toContain('Say what was wrong')
    expect(markTask).not.toHaveBeenCalled()

    const field = document.querySelector('.p-drawer textarea')
    field.value = ' The jar is not wax. '
    field.dispatchEvent(new Event('input'))
    getTask.mockResolvedValue(detail({ owner_mark: 'wrong', owner_note: 'The jar is not wax.' }))
    await click('Mark as wrong')

    expect(markTask).toHaveBeenCalledWith('c-sample', 't1', 'wrong', 'The jar is not wax.')
    expect(text()).toContain('You marked this as wrong: The jar is not wax.')
  })

  it('is not offered to staff, nor for work that is not finished', async () => {
    await open(stuck())
    expect(text()).not.toContain('Was this good work?')
    wrapper.unmount()

    useSessionStore().selectCompany('c-real')
    await open(detail())
    expect(text()).not.toContain('Was this good work?')
  })
})

it('the X closes the drawer at once, also when the address is slow to change', async () => {
  await open(detail())
  document.querySelector('.p-drawer-close-button').click()
  await flushPromises()

  expect(wrapper.emitted('close')).toHaveLength(1)
  // The task id has not changed yet: the drawer must not wait for that
  expect(wrapper.findComponent({ name: 'Drawer' }).props('visible')).toBe(false)

  await wrapper.setProps({ taskId: 't2' })
  expect(wrapper.findComponent({ name: 'Drawer' }).props('visible')).toBe(true)
})

it('its X has a name of its own, so that it is not mixed up with the Close of another window', async () => {
  await open(detail())

  const names = [...document.querySelectorAll('button[aria-label]')].map((b) => b.ariaLabel)
  expect(names).toContain('Close this task')
  expect(names).not.toContain('Close')
})
