import { beforeEach, describe, expect, it, vi } from 'vitest'

import { listItems, listMovements } from '@/api/inventory.js'
import { getLedgerSummary, listLedgerEntries } from '@/api/ledger.js'
import { getOverview } from '@/api/overview.js'

import { jsonResponse } from '../helpers.js'

let fetchMock

beforeEach(() => {
  fetchMock = vi.fn()
  vi.stubGlobal('fetch', fetchMock)
})

const lastUrl = () => fetchMock.mock.lastCall[0]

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
