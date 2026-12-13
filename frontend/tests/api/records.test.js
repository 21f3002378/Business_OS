import { beforeEach, describe, expect, it, vi } from 'vitest'

import { listItems, listMovements } from '@/api/inventory.js'
import { getLedgerSummary, listLedgerEntries } from '@/api/ledger.js'
import { getProfile } from '@/api/members.js'
import { getOverview } from '@/api/overview.js'
import { askForWork, getTask, listTasks, retryTask } from '@/api/tasks.js'

import { jsonResponse } from '../helpers.js'

let fetchMock

beforeEach(() => {
  fetchMock = vi.fn()
  vi.stubGlobal('fetch', fetchMock)
})

const lastUrl = () => fetchMock.mock.lastCall[0]

describe('tasks and profiles API', () => {
  it('reads tasks, one task and a profile', async () => {
    fetchMock.mockImplementation(async () => jsonResponse(200, { tasks: [], next_cursor: null }))

    expect(await listTasks('c1', { view: 'today' })).toEqual({ items: [], nextCursor: null })
    expect(lastUrl()).toBe('/api/v1/companies/c1/tasks?view=today')
    await listTasks('c1', { memberId: 'm1', cursor: 'x' })
    expect(lastUrl()).toBe('/api/v1/companies/c1/tasks?member_id=m1&cursor=x')
    await getTask('c1', 't1')
    expect(lastUrl()).toBe('/api/v1/companies/c1/tasks/t1')
    await getProfile('c1', 'm1')
    expect(lastUrl()).toBe('/api/v1/companies/c1/members/m1')
  })

  it('asks for work and tries a task again', async () => {
    fetchMock.mockImplementation(async () => jsonResponse(201, {}))

    await askForWork('c1', { memberId: 'm1', type: 'inv.stock_report' })
    expect(lastUrl()).toBe('/api/v1/companies/c1/tasks')
    expect(JSON.parse(fetchMock.mock.lastCall[1].body)).toEqual({
      member_id: 'm1',
      type: 'inv.stock_report',
    })
    await retryTask('c1', 't1')
    expect(lastUrl()).toBe('/api/v1/companies/c1/tasks/t1/retry')
    expect(fetchMock.mock.lastCall[1].method).toBe('POST')
  })
})

describe('overview, ledger and inventory API', () => {
  it('reads the key numbers and the totals', async () => {
    fetchMock.mockImplementation(async () => jsonResponse(200, { currency: 'INR' }))

    await getOverview('c1')
    expect(lastUrl()).toBe('/api/v1/companies/c1/overview')
    await getLedgerSummary('c1')
    expect(lastUrl()).toBe('/api/v1/companies/c1/ledger/summary')
  })

  it('reads one page of entries and leaves out empty filters', async () => {
    const entries = [{ id: 'e1' }]
    fetchMock.mockImplementation(async () => jsonResponse(200, { entries, next_cursor: 'a+b=' }))

    const page = await listLedgerEntries('c1', { kind: null, cursor: null })
    expect(lastUrl()).toBe('/api/v1/companies/c1/ledger')
    expect(page).toEqual({ items: entries, nextCursor: 'a+b=' })

    await listLedgerEntries('c1', { kind: 'income', cursor: page.nextCursor })
    expect(lastUrl()).toBe('/api/v1/companies/c1/ledger?kind=income&cursor=a%2Bb%3D')
  })

  it('reads items and the movements of one item', async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(200, { items: [], next_cursor: null }))
    await listItems('c1', { kind: 'product' })
    expect(lastUrl()).toBe('/api/v1/companies/c1/inventory/items?kind=product')

    fetchMock.mockResolvedValueOnce(jsonResponse(200, { movements: [{ id: 'm' }], next_cursor: null }))
    const page = await listMovements('c1', { itemId: 'i1', cursor: 'x' })
    expect(lastUrl()).toBe('/api/v1/companies/c1/inventory/items/i1/movements?cursor=x')
    expect(page.items).toEqual([{ id: 'm' }])
  })
})
