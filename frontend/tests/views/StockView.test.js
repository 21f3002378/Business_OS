import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ApiError } from '@/api/client.js'
import { listItems, listMovements } from '@/api/inventory.js'
import { useSessionStore } from '@/stores/session.js'
import StockView from '@/views/StockView.vue'

import { ME } from '../helpers.js'

vi.mock('@/api/inventory.js', () => ({ listItems: vi.fn(), listMovements: vi.fn() }))

const WAX = {
  id: 'wax',
  kind: 'material',
  name: 'Soy wax',
  unit: 'kg',
  on_hand: '18.25',
  days_left: 6,
  reorder: true,
  reorder_days: 14,
  sale_price_minor: null,
}
const CANDLE = {
  id: 'rose',
  kind: 'product',
  name: 'Rose jar candle',
  unit: 'pcs',
  on_hand: '13',
  days_left: null,
  reorder: false,
  reorder_days: null,
  sale_price_minor: 44900,
}

let wrapper

beforeEach(() => {
  vi.resetAllMocks()
  localStorage.clear()
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.user = ME.user
  session.memberships = ME.memberships
})

afterEach(() => wrapper?.unmount())

async function mountView(path = '/stock') {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/stock', component: StockView }],
  })
  await router.push(path)
  wrapper = mount(StockView, {
    attachTo: document.body,
    global: { plugins: [PrimeVue, router] },
  })
  await flushPromises()
  return router
}

describe('Stock page', () => {
  it('shows quantity, days left, and a mark on what to reorder', async () => {
    listItems.mockResolvedValue({ items: [WAX, CANDLE], nextCursor: null })

    await mountView()

    const rows = wrapper.findAll('tbody tr').map((row) => row.text().replace(/\s+/g, ' '))
    expect(rows[0]).toContain('Soy wax')
    expect(rows[0]).toContain('18.25 kg')
    expect(rows[0]).toContain('6 days')
    expect(rows[0]).toContain('Reorder')
    expect(rows[1]).toContain('sells for ₹449')
    expect(rows[1]).toContain('Not used lately')
    expect(rows[1]).not.toContain('Reorder')
  })

  it('opens the movements of an item and keeps it in the URL', async () => {
    listItems.mockResolvedValue({ items: [WAX, CANDLE], nextCursor: null })
    listMovements.mockResolvedValue({
      items: [
        { id: 'm1', moved_on: '2026-12-12', quantity: '-2.16', reason: 'production', note: null },
        { id: 'm2', moved_on: '2026-12-01', quantity: '20', reason: 'purchase', note: null },
        { id: 'm3', moved_on: '2026-06-17', quantity: '25', reason: 'adjustment', note: 'Opening stock' },
      ],
      nextCursor: null,
    })
    const router = await mountView()

    await wrapper.findAll('.link-button')[0].trigger('click')
    await flushPromises()

    expect(router.currentRoute.value.query).toEqual({ item: 'wax' })
    expect(listMovements).toHaveBeenCalledWith('c-sample', { itemId: 'wax', cursor: null })
    const drawer = document.querySelector('.p-drawer').textContent
    expect(drawer).toContain('Used in production')
    expect(drawer).toContain('−2.16 kg')
    expect(drawer).toContain('Received from supplier')
    expect(drawer).toContain('+20 kg')
    expect(drawer).toContain('Opening stock')
  })

  it('opens the drawer from a link', async () => {
    listItems.mockResolvedValue({ items: [WAX], nextCursor: null })
    listMovements.mockResolvedValue({ items: [], nextCursor: null })

    await mountView('/stock?item=wax')

    expect(document.querySelector('.p-drawer').textContent).toContain('This item has not moved yet.')
  })

  it('explains an error and tries again', async () => {
    listItems.mockRejectedValueOnce(new ApiError(0, 'network_error', 'Cannot be reached.'))
    listItems.mockResolvedValueOnce({ items: [], nextCursor: null })
    await mountView()
    expect(wrapper.text()).toContain('Cannot be reached.')

    const retry = wrapper.findAll('button').find((button) => button.text() === 'Try again')
    await retry.trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('There are no products or materials yet.')
  })
})
