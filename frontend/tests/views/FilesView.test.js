import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as api from '@/api/files.js'
import { useOrgStore } from '@/stores/org.js'
import { useSessionStore } from '@/stores/session.js'
import FilesView from '@/views/FilesView.vue'

vi.mock('@/api/files.js')

const file = {
  id: 'f1',
  name: 'Return rule.pdf',
  kind: 'pdf',
  size: 12000,
  department_key: null,
  ai_may_read: false,
}

async function open() {
  setActivePinia(createPinia())
  useSessionStore().memberships = [{ company_id: 'c1', role: 'owner', packs: [] }]
  useOrgStore().load = vi.fn()
  api.getFiles.mockResolvedValue({ files: [{ ...file }] })
  api.downloadUrl.mockReturnValue('/api/v1/companies/c1/files/f1/download')
  const wrapper = mount(FilesView, { global: { plugins: [PrimeVue] } })
  await flushPromises()
  return wrapper
}

describe('files', () => {
  beforeEach(() => vi.resetAllMocks())

  it('shows a file with the switch off', async () => {
    const wrapper = await open()
    expect(wrapper.text()).toContain('Return rule.pdf')
    expect(wrapper.find('input[type=checkbox]').element.checked).toBe(false)
  })

  it('lets the owner allow the AI to read it', async () => {
    api.changeFile.mockResolvedValue({ ...file, ai_may_read: true })
    const wrapper = await open()
    await wrapper.find('input[type=checkbox]').setValue(true)
    expect(api.changeFile).toHaveBeenCalledWith('c1', 'f1', { ai_may_read: true })
  })

  it('deletes only on the second press', async () => {
    api.deleteFile.mockResolvedValue({ ok: true })
    const wrapper = await open()
    const press = (label) =>
      wrapper.findAll('button').find((b) => b.text() === label).trigger('click')
    await press('Delete')
    expect(api.deleteFile).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('deleted for good')
    await press('Yes, delete it')
    expect(api.deleteFile).toHaveBeenCalledWith('c1', 'f1')
  })

  it('refuses a file over 2 MB before sending it', async () => {
    const wrapper = await open()
    const input = wrapper.find('[data-picker]')
    Object.defineProperty(input.element, 'files', {
      value: [{ name: 'big.txt', size: 3 * 1024 * 1024 }],
    })
    await input.trigger('change')
    expect(api.addFile).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('larger than 2 MB')
  })
})
