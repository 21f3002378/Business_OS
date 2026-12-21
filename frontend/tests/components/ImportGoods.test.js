import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '@/api/client.js'
import { listImports, lookAtGoods, saveGoods, undoImport } from '@/api/importing.js'
import ImportGoods from '@/components/stock/ImportGoods.vue'

vi.mock('@/api/importing.js', () => ({
  lookAtGoods: vi.fn(),
  saveGoods: vi.fn(),
  listImports: vi.fn(),
  undoImport: vi.fn(),
}))

const LINE = {
  line: 2,
  name: 'Lavender candle',
  unit: 'pcs',
  price_minor: 45000,
  old_price_minor: null,
  kind: 'product',
  count: null,
  on: null,
  phone: null,
  what: null,
  action: 'new',
}
const LOOK = (more = {}) => ({
  kind: 'goods',
  currency: 'INR',
  columns: [],
  lines: [LINE],
  problems: [],
  new: 1,
  batch: null,
  ...more,
})
const BATCH = {
  id: 'b1',
  kind: 'goods',
  status: 'saved',
  summary: '1 goods',
  created_at: '2026-12-14T10:00:00Z',
}

let wrapper
beforeEach(() => {
  vi.resetAllMocks()
  listImports.mockResolvedValue({ batches: [] })
})
afterEach(() => wrapper?.unmount())

async function show(kind = 'goods') {
  wrapper = mount(ImportGoods, {
    props: { companyId: 'c1', kind },
    global: { plugins: [PrimeVue] },
  })
  await flushPromises()
}
const button = (label) => wrapper.findAll('button').find((b) => b.text() === label)
const text = () => wrapper.text().replace(/\s+/g, ' ')

describe('bringing in goods', () => {
  it('looks first, shows the line and saves only on the button', async () => {
    lookAtGoods.mockResolvedValue(LOOK())
    saveGoods.mockResolvedValue(LOOK({ batch: BATCH }))
    await show()
    await wrapper.find('textarea').setValue('Name\tUnit\nLavender candle\tpcs')
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(lookAtGoods).toHaveBeenCalledWith('c1', 'goods', 'Name\tUnit\nLavender candle\tpcs')
    expect(saveGoods).not.toHaveBeenCalled()
    expect(text()).toContain('Lavender candle')

    await button('Save all of it').trigger('click')
    await flushPromises()
    expect(saveGoods).toHaveBeenCalledWith('c1', 'goods', 'Name\tUnit\nLavender candle\tpcs')
    expect(text()).toContain('Saved: 1 goods')
  })

  it('shows a price that changes', async () => {
    lookAtGoods.mockResolvedValue(
      LOOK({ lines: [{ ...LINE, action: 'changes', old_price_minor: 40000 }] }),
    )
    await show('prices')
    await wrapper.find('textarea').setValue('x')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(text()).toContain('Price changes')
    expect(text()).toContain('₹400')
    expect(text()).toContain('₹450')
  })

  it('offers no save while a line is wrong', async () => {
    lookAtGoods.mockResolvedValue(LOOK({ problems: [{ line: 3, text: 'The unit is missing.' }] }))
    await show()
    await wrapper.find('textarea').setValue('x')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(text()).toContain('Line 3: The unit is missing.')
    expect(button('Save all of it')).toBeUndefined()
  })

  it('undoes an earlier import and shows what the server says when it cannot', async () => {
    listImports.mockResolvedValue({ batches: [BATCH] })
    undoImport.mockRejectedValueOnce(new ApiError(409, 'import_changed', 'Jar was used.'))
    await show()
    await button('Undo this import').trigger('click')
    await flushPromises()
    expect(undoImport).toHaveBeenCalledWith('c1', 'b1')
    expect(text()).toContain('Jar was used.')

    undoImport.mockResolvedValueOnce({ ...BATCH, status: 'undone' })
    listImports.mockResolvedValue({ batches: [{ ...BATCH, status: 'undone' }] })
    await button('Undo this import').trigger('click')
    await flushPromises()
    expect(text()).toContain('Taken back')
  })
})
