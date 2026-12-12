import { beforeEach, describe, expect, it, vi } from 'vitest'

import { createCompany, getCompany, getOrgGraph, listTemplates } from '@/api/companies.js'

import { jsonResponse } from '../helpers.js'

let fetchMock

beforeEach(() => {
  fetchMock = vi.fn()
  vi.stubGlobal('fetch', fetchMock)
})

describe('companies API', () => {
  it('lists templates', async () => {
    const templates = [{ key: 'product_maker', version: 1, name: 'Product maker', description: '' }]
    fetchMock.mockResolvedValue(jsonResponse(200, { templates }))

    await expect(listTemplates()).resolves.toEqual(templates)
    expect(fetchMock.mock.calls[0][0]).toBe('/api/v1/templates')
  })

  it('creates a company with the field names the API expects', async () => {
    fetchMock.mockResolvedValue(jsonResponse(201, { id: 'c1' }))

    await createCompany({ name: 'Sitara Candles', templateKey: 'product_maker', isSample: true })

    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/v1/companies')
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body)).toEqual({
      name: 'Sitara Candles',
      template_key: 'product_maker',
      is_sample: true,
    })
  })

  it('reads one company and its org graph', async () => {
    fetchMock.mockImplementation(async () => jsonResponse(200, {}))

    await getCompany('c1')
    await getOrgGraph('c1')

    expect(fetchMock.mock.calls.map((call) => call[0])).toEqual([
      '/api/v1/companies/c1',
      '/api/v1/companies/c1/org/graph',
    ])
  })
})
