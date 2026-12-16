import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import * as api from '@/api/lists.js'
import ListProposal from '@/components/ListProposal.vue'
import { fromForm, toCsv } from '@/lib/listValues.js'
import { requestWords } from '@/lib/requests.js'
import { useOrgStore } from '@/stores/org.js'
import { useSessionStore } from '@/stores/session.js'
import ListView from '@/views/ListView.vue'
import ListsView from '@/views/ListsView.vue'

vi.mock('@/api/lists.js')

const fields = [
  { key: 'f1', label: 'Vendor', kind: 'text' },
  { key: 'f2', label: 'Fee', kind: 'money' },
]

async function open(component, { owner = true, path = '/lists/l1' } = {}) {
  setActivePinia(createPinia())
  const session = useSessionStore()
  session.memberships = [{ company_id: 'c1', role: owner ? 'owner' : 'staff', packs: [] }]
  useOrgStore().load = vi.fn()
  const page = { template: '<div />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/lists', component: page },
      { path: '/lists/:listId', component: page },
      { path: '/team', name: 'team', component: page },
    ],
  })
  router.push(path)
  await router.isReady()
  const wrapper = mount(component, { global: { plugins: [router, PrimeVue] } })
  await flushPromises()
  return wrapper
}

describe('lists', () => {
  beforeEach(() => vi.resetAllMocks())

  it('asks the Tool maker for a new list', async () => {
    api.getLists.mockResolvedValue({ lists: [] })
    api.askForList.mockResolvedValue({ task_id: 't1' })
    const wrapper = await open(ListsView, { path: '/lists' })
    await wrapper.find('textarea').setValue('a list of my vendors')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(api.askForList).toHaveBeenCalledWith('c1', 'a list of my vendors')
    expect(wrapper.text()).toContain('nothing is made before your yes')
  })

  it('gives staff no box to ask with', async () => {
    api.getLists.mockResolvedValue({ lists: [] })
    const wrapper = await open(ListsView, { owner: false, path: '/lists' })
    expect(wrapper.find('form').exists()).toBe(false)
  })

  it('adds a line with the amount in paise', async () => {
    api.getList.mockResolvedValue({
      id: 'l1', name: 'Vendors', purpose: '', may_change: true, fields, rows: [],
    })
    api.addRow.mockResolvedValue({ id: 'r1' })
    const wrapper = await open(ListView)
    await wrapper.findAll('button').find((b) => b.text() === 'Add a line').trigger('click')
    const inputs = wrapper.findAll('[data-form="row"] input')
    await inputs[0].setValue('Sharma')
    await inputs[1].setValue('1,250')
    await wrapper.find('[data-form="row"]').trigger('submit')
    await flushPromises()
    expect(api.addRow).toHaveBeenCalledWith('c1', 'l1', { f1: 'Sharma', f2: 125000 })
  })

  it('puts a line away only on the second press', async () => {
    api.getList.mockResolvedValue({
      id: 'l1', name: 'Vendors', purpose: '', may_change: true, fields,
      rows: [{ id: 'r1', data: { f1: 'Sharma' } }],
    })
    const wrapper = await open(ListView)
    const press = () =>
      wrapper.findAll('button').find((b) => b.text().includes('ut ') || b.text().includes('put it')).trigger('click')
    await press()
    expect(api.archiveRow).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('Yes, put it away')
  })

  it('shows no buttons that change anything to somebody who may only read', async () => {
    api.getList.mockResolvedValue({
      id: 'l1', name: 'Vendors', purpose: '', may_change: false, fields,
      rows: [{ id: 'r1', data: { f1: 'Sharma' } }],
    })
    const wrapper = await open(ListView, { owner: false })
    expect(wrapper.text()).toContain('Sharma')
    expect(wrapper.text()).not.toContain('Add a line')
    expect(wrapper.text()).not.toContain('Put away')
  })

  it('writes a file that no spreadsheet runs as a formula', () => {
    const csv = toCsv(fields, [{ data: { f1: '=1+1' } }, { data: { f1: 'a,b' } }], {}, 'INR')
    expect(csv).toBe('Vendor,Fee\r\n\'=1+1,\r\n"a,b",')
  })

  it('empties a field that was cleared', () => {
    expect(fromForm(fields[1], '  ')).toBe(null)
  })

  it('shows a proposal with its practice lines and its own buttons', () => {
    const proposal = {
      purpose: 'Who we buy from.',
      fields: [{ label: 'Vendor', kind: 'text' }],
      rows: [['First example'], ['Second example'], ['Third example']],
      reminder: { field: 'Next visit', days_before: 2 },
      see: [],
      change: [],
    }
    const wrapper = mount(ListProposal, { props: { proposal } })
    expect(wrapper.findAll('tbody tr')).toHaveLength(3)
    expect(wrapper.text()).toContain('2 days before')
    expect(wrapper.text()).toContain('Only you see it.')
    expect(requestWords({ list_proposal: proposal }).approve).toBe('Make this list')
  })
})
