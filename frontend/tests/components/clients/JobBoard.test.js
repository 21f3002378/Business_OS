import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { choosePieceOwner, getPieces, givePieces, savePieces } from '@/api/clientWork.js'
import { takeStep } from '@/api/people.js'
import JobBoard from '@/components/clients/JobBoard.vue'

vi.mock('@/api/clientWork.js', () => ({
  getPieces: vi.fn(),
  savePieces: vi.fn(),
  splitJob: vi.fn(),
  givePieces: vi.fn(),
  choosePieceOwner: vi.fn(),
}))
vi.mock('@/api/people.js', () => ({ takeStep: vi.fn() }))

const piece = (more = {}) => ({
  id: 'p1',
  position: 1,
  title: 'Build the pages',
  skill: 'website',
  days: 5,
  after_id: null,
  status: 'planned',
  person_id: null,
  person_name: null,
  starts_on: '2026-12-21',
  due_on: '2026-12-26',
  source: 'quote_line:1',
  work_status: null,
  task_id: null,
  late: false,
  ...more,
})
const PEOPLE = [{ id: 'r', name: 'Ravi', title: 'Developer' }]
const found = (pieces, more = {}) => ({ quote_id: 'q', pieces, people: PEOPLE, can_split: false, ...more })

let wrapper
beforeEach(() => vi.resetAllMocks())
afterEach(() => wrapper?.unmount())

async function show() {
  wrapper = mount(JobBoard, {
    props: { companyId: 'c', quoteId: 'q' },
    global: { plugins: [PrimeVue] },
  })
  await flushPromises()
}
const button = (label) => wrapper.findAll('button').find((each) => each.text() === label)

describe('JobBoard', () => {
  it('gives the work only after the owner presses the yes', async () => {
    getPieces.mockResolvedValue(found([piece({ person_id: 'r', person_name: 'Ravi' })]))
    givePieces.mockResolvedValue(found([]))
    await show()
    expect(wrapper.text()).toContain('Build the pages')
    expect(givePieces).not.toHaveBeenCalled()

    await button('Yes, give the work').trigger('click')
    await flushPromises()

    expect(givePieces).toHaveBeenCalledWith('c', 'q')
  })

  it('changes who does a planned piece', async () => {
    getPieces.mockResolvedValue(found([piece()]))
    choosePieceOwner.mockResolvedValue(found([]))
    await show()

    await wrapper.get('select').setValue('r')
    await flushPromises()

    expect(choosePieceOwner).toHaveBeenCalledWith('c', 'q', 'p1', 'r')
  })

  it('lets the owner write the pieces without any AI', async () => {
    getPieces.mockResolvedValue(found([]))
    savePieces.mockResolvedValue(found([]))
    await show()

    await button('Write the pieces myself').trigger('click')
    await wrapper.get('input[aria-label="Piece 1"]').setValue('Everything')
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(savePieces).toHaveBeenCalledWith('c', 'q', [
      { title: 'Everything', days: 1, after: null },
    ])
  })

  it('shows the board in four columns, with late work marked, and moves a card by its step', async () => {
    getPieces.mockResolvedValue(
      found([
        piece({ id: 'a', title: 'Todo piece', status: 'given', work_status: 'given', task_id: 't1', person_name: 'Ravi', late: true }),
        piece({ id: 'b', title: 'Doing piece', status: 'given', work_status: 'started', task_id: 't2', person_name: 'Ravi' }),
        piece({ id: 'c', title: 'Check piece', status: 'given', work_status: 'handed_in', task_id: 't3', person_name: 'Ravi' }),
        piece({ id: 'd', title: 'Done piece', status: 'given', work_status: 'done', task_id: 't4', person_name: 'Ravi' }),
      ]),
    )
    takeStep.mockResolvedValue({})
    await show()

    const columns = wrapper.findAll('.column')
    expect(columns.map((each) => each.get('h4').text().replace(/\d+$/, '').trim())).toEqual([
      'To do',
      'Doing',
      'To check',
      'Done',
    ])
    expect(columns[0].text()).toContain('Todo piece')
    expect(columns[0].text()).toContain('Late')
    expect(columns[3].text()).toContain('Done piece')

    await columns[0].findAll('button').find((each) => each.text() === 'Start').trigger('click')
    await flushPromises()
    expect(takeStep).toHaveBeenCalledWith('c', 't1', 'start', undefined)

    await columns[2].findAll('button').find((each) => each.text() === 'Send back').trigger('click')
    await wrapper.get('input[aria-label="What is to be done better"]').setValue('Fix the colours')
    await wrapper.get('form.back').trigger('submit')
    await flushPromises()
    expect(takeStep).toHaveBeenLastCalledWith('c', 't3', 'send_back', 'Fix the colours')
  })
})
