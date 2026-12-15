import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '@/api/client.js'
import { lookAtTable, saveTable } from '@/api/importing.js'
import { readTable } from '@/lib/readFile.js'
import { useSessionStore } from '@/stores/session.js'
import ImportView from '@/views/ImportView.vue'

import { ME } from '../helpers.js'

vi.mock('@/api/importing.js', () => ({
  lookAtTable: vi.fn(),
  saveTable: vi.fn(),
  lookAtGoods: vi.fn(),
  saveGoods: vi.fn(),
  listImports: vi.fn().mockResolvedValue({ batches: [] }),
  undoImport: vi.fn(),
}))

const TABLE = 'Party\tBalance\tDate\nRavi\t1,200\t5/3/2026'
const line = (more = {}) => ({
  line: 2,
  name: 'Ravi',
  phone: null,
  email: null,
  amount_minor: 120000,
  on: '2026-03-05',
  reference: null,
  what: null,
  customer_is_new: true,
  bill_is_new: true,
  ...more,
})
const look = (more = {}) => ({
  currency: 'INR',
  columns: [
    { written: 'Party', label: 'Customer' },
    { written: 'Balance', label: 'Still to pay' },
    { written: 'Area', label: null },
  ],
  lines: [line()],
  problems: [],
  new_customers: 1,
  new_bills: 1,
  total_minor: 120000,
  ...more,
})

let wrapper

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = ME.user
  session.memberships = [{ ...ME.memberships[0], is_sample: false }]
})

afterEach(() => wrapper?.unmount())

function show() {
  wrapper = mount(ImportView, {
    attachTo: document.body,
    global: { plugins: [PrimeVue], stubs: { RouterLink: RouterLinkStub } },
  })
}

const text = () => wrapper.text().replace(/\s+/g, ' ')
const button = (label) => wrapper.findAll('button').find((b) => b.text() === label)

async function paste(answer = look()) {
  lookAtTable.mockResolvedValue(answer)
  await wrapper.find('textarea').setValue(TABLE)
  await wrapper.find('form').trigger('submit')
  await flushPromises()
}

describe('bringing in a table', () => {
  it('shows everything before anything is saved', async () => {
    show()
    await paste()

    expect(lookAtTable).toHaveBeenCalledWith('c-sample', TABLE)
    expect(saveTable).not.toHaveBeenCalled()
    for (const part of [
      '1 new customer',
      '1 new bill',
      '₹1,200',
      'Party as “Customer”',
      'Left out: Area.',
      'Ravi',
      '5 Mar 2026',
    ]) {
      expect(text()).toContain(part)
    }

    saveTable.mockResolvedValue(look())
    button('Save all of it').trigger('click')
    button('Save all of it').trigger('click')
    await flushPromises()
    expect(saveTable).toHaveBeenCalledTimes(1)
    expect(saveTable).toHaveBeenCalledWith('c-sample', TABLE)
    expect(text()).toContain('Saved: 1 new customer')
  })

  it('names the line of every problem and cannot be saved', async () => {
    show()
    await paste(look({ problems: [{ line: 3, text: 'The amount "5k" is not clear.' }] }))

    expect(text()).toContain('Line 3: The amount "5k" is not clear.')
    expect(button('Save all of it')).toBeUndefined()

    await button('Back to the table').trigger('click')
    // What was pasted is still there to be corrected
    expect(wrapper.find('textarea').element.value).toBe(TABLE)
  })

  it('says when everything is there already', async () => {
    show()
    await paste(
      look({
        lines: [line({ customer_is_new: false, bill_is_new: false })],
        new_customers: 0,
        new_bills: 0,
        total_minor: 0,
      }),
    )
    expect(text()).toContain('There is nothing to save.')
    expect(button('Save all of it')).toBeUndefined()
  })

  it('shows what the server does not understand', async () => {
    show()
    await wrapper.find('form').trigger('submit')
    expect(lookAtTable).not.toHaveBeenCalled()

    lookAtTable.mockRejectedValue(new ApiError(422, 'no_column_names', 'The first line has to say'))
    await wrapper.find('textarea').setValue('Ravi,500')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(text()).toContain('The first line has to say')
  })

  it('is not for a sample company', () => {
    useSessionStore().memberships = ME.memberships
    show()
    expect(text()).toContain('real customers do not belong here')
    expect(wrapper.find('textarea').exists()).toBe(false)
  })
})

describe('reading a file', () => {
  const file = (bytes, size = bytes.length) => ({
    size,
    arrayBuffer: async () => new Uint8Array(bytes).buffer,
  })

  it('reads CSV, also from older programs', async () => {
    expect(await readTable(file(new TextEncoder().encode('Name\nJosé')))).toBe('Name\nJosé')
    expect(await readTable(file([0x4a, 0x6f, 0x73, 0xe9]))).toBe('José')
  })

  it('says what to do with an Excel file or a very large one', async () => {
    await expect(readTable(file([0x50, 0x4b, 3, 4]))).rejects.toThrow('Excel')
    await expect(readTable(file([1], 2_000_000))).rejects.toThrow('too large')
  })
})
