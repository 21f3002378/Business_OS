import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as companiesApi from '@/api/companies.js'
import { ApiError } from '@/api/client.js'
import { useOrgStore } from '@/stores/org.js'

import { ORG_GRAPH } from '../helpers.js'

vi.mock('@/api/companies.js', () => ({ getOrgGraph: vi.fn() }))

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
})

/** A promise the test resolves by hand, to control response order. */
function deferred() {
  let resolve
  const promise = new Promise((r) => {
    resolve = r
  })
  return { promise, resolve }
}

describe('org store', () => {
  it('loads the org graph and builds the tree', async () => {
    companiesApi.getOrgGraph.mockResolvedValue(ORG_GRAPH)
    const org = useOrgStore()

    await org.load('c-sample')

    expect(companiesApi.getOrgGraph).toHaveBeenCalledWith('c-sample')
    expect(org.loading).toBe(false)
    expect(org.tree[0].member.display_name).toBe('Aditi')
    expect(org.membersById.get('ravi').title).toBe('Production Lead')
    expect(org.departmentsById.get('d-inv').name).toBe('Inventory')
  })

  it('does not reload the company already shown unless asked to', async () => {
    companiesApi.getOrgGraph.mockResolvedValue(ORG_GRAPH)
    const org = useOrgStore()

    await org.load('c-sample')
    await org.load('c-sample')
    expect(companiesApi.getOrgGraph).toHaveBeenCalledTimes(1)

    await org.load('c-sample', { force: true })
    expect(companiesApi.getOrgGraph).toHaveBeenCalledTimes(2)
  })

  it('keeps the error so the page can show it and retry', async () => {
    companiesApi.getOrgGraph.mockRejectedValueOnce(
      new ApiError(404, 'company_not_found', 'We could not find that company.'),
    )
    companiesApi.getOrgGraph.mockResolvedValueOnce(ORG_GRAPH)
    const org = useOrgStore()

    await org.load('c-sample')
    expect(org.error.message).toBe('We could not find that company.')
    expect(org.graph).toBeNull()

    await org.load('c-sample')
    expect(org.error).toBeNull()
    expect(org.graph.company_id).toBe('c-sample')
  })

  it("never shows the previous company's team after a quick switch", async () => {
    const first = deferred()
    const second = deferred()
    companiesApi.getOrgGraph.mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise)
    const org = useOrgStore()

    const loadA = org.load('c-a')
    const loadB = org.load('c-b')
    second.resolve({ ...ORG_GRAPH, company_id: 'c-b' })
    first.resolve({ ...ORG_GRAPH, company_id: 'c-a' })
    await Promise.all([loadA, loadB])

    expect(org.graph.company_id).toBe('c-b')
    expect(org.loading).toBe(false)
  })
})
